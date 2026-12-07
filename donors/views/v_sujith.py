"""Sujith Chitram — request list (index), detail, post/edit/my requests."""
from django.contrib import messages
from django.db import transaction
from django import forms
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404, redirect, render
from rest_framework import status as http_status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from django.utils import timezone
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import ListView, DetailView

from ..forms import RequestForm, EditRequestForm, MessageForm
from ..models import BloodRequest, BloodType, RequestImage, SearchQuery, Review
from ..serializers import BloodRequestSerializer
from ..tasks import notify_matching_donors
from ._helpers import SafePaginationMixin, track_visit, remember_recent


class RequestListView(SafePaginationMixin, ListView):
    model = BloodRequest
    template_name = "donors/home.html"
    context_object_name = "requests"
    paginate_by = 9

    def get_queryset(self):
        # lec4: custom QuerySet manager methods (BloodRequestQuerySet.active / critical)
        qs = BloodRequest.objects.active().select_related("requester", "blood_type")
        keyword = self.request.GET.get("keyword", "").strip()
        blood_type = self.request.GET.get("blood_type", "")
        # ignore a bad/unknown blood type id instead of crashing with a 500
        if not (blood_type.isdigit() and BloodType.objects.filter(pk=blood_type).exists()):
            blood_type = ""
        city = self.request.GET.get("city", "").strip()
        if keyword:
            qs = qs.filter(Q(patient__icontains=keyword) | Q(hospital__icontains=keyword) | Q(notes__icontains=keyword))
        if blood_type:
            qs = qs.filter(blood_type_id=blood_type)
        if city:
            qs = qs.filter(city__icontains=city)
        urgency = self.request.GET.get("urgency")
        if urgency in ("normal", "urgent", "critical"):
            qs = qs.filter(urgency=urgency)

        # log the search once per request (get_queryset must not be called twice)
        if (keyword or blood_type or city) and not getattr(self, "_search_logged", False):
            self._search_logged = True
            SearchQuery.objects.create(
                user=self.request.user if self.request.user.is_authenticated else None,
                keyword=keyword, blood_type_id=blood_type or None)
            remember_recent(self.request, "recent_searches", keyword or city or "blood-type filter")
        return qs

    def get_context_data(self, **kwargs):
        from ..forms import SearchForm
        from ..models import DonorProfile
        ctx = super().get_context_data(**kwargs)
        ctx["form"] = SearchForm(self.request.GET or None)
        ctx["total"] = ctx["paginator"].count if ctx.get("paginator") else len(ctx["requests"])
        # real, live numbers for the stats band (Sujith)
        active = BloodRequest.objects.active()
        ctx["stats"] = {
            "open": active.count(),
            "critical": active.critical().count(),
            "fulfilled": BloodRequest.objects.filter(status="fulfilled").count(),
            "donors": DonorProfile.objects.filter(available=True).count(),
            "cities": BloodRequest.objects.values("city").distinct().count(),
        }
        ctx["active_urgency"] = self.request.GET.get("urgency", "")
        # keep the current filters when moving between pages
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["filter_qs"] = params.urlencode()
        return ctx

    def get(self, request, *args, **kwargs):
        track_visit(request)
        response = super().get(request, *args, **kwargs)
        if not request.COOKIES.get("first_visit"):
            response.set_cookie("first_visit", timezone.now().date().isoformat(),
                                max_age=60 * 60 * 24 * 365)
        return response


class RequestDetailView(DetailView):
    model = BloodRequest
    template_name = "donors/request_detail.html"
    context_object_name = "request_obj"

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        remember_recent(request, "recently_viewed", self.object.id)
        return response

    def get_context_data(self, **kwargs):
        from ..forms import GuestOfferForm
        ctx = super().get_context_data(**kwargs)
        req = self.object
        ctx["images"] = req.images.all()
        ctx["reviews"] = Review.objects.filter(user=req.requester).select_related("reviewer")
        ctx["avg_rating"] = ctx["reviews"].aggregate(a=Avg("rating"))["a"]
        ctx["message_form"] = MessageForm()
        from ..forms import ReportForm
        ctx["report_form"] = ReportForm()
        ctx["already_reported"] = req.id in self.request.session.get("reported_requests", [])
        ctx["guest_form"] = GuestOfferForm(initial={"blood_type": req.blood_type_id})
        # the owner sees who has offered (members + guests)
        if self.request.user == req.requester:
            ctx["guest_offers"] = req.guest_offers.select_related("blood_type")
            ctx["donor_offers"] = req.messages.filter(
                body__icontains="can donate").select_related("sender")
            # compatible donors: available donors whose type can give to this patient,
            # people in the same city first
            from ..models import DonorProfile
            matches = (DonorProfile.objects
                       .filter(available=True,
                               blood_type__name__in=req.blood_type.donor_type_names())
                       .exclude(user=req.requester)
                       .select_related("user", "blood_type"))
            ctx["matching_donors"] = sorted(
                matches, key=lambda d: (d.city.lower() != req.city.lower(), d.user.username))[:6]
        ctx["compatible_types"] = req.blood_type.donor_type_names()
        # is this request saved (bookmarked) in the guest/user session?
        ctx["is_saved"] = req.id in self.request.session.get("saved_requests", [])
        return ctx


def _attach_photo(request, req):
    """Save an optional requisition photo, but only if it really is an image."""
    upload = request.FILES.get("image")
    if not upload:
        return True
    try:
        forms.ImageField().clean(upload)
    except forms.ValidationError:
        messages.warning(request, "The photo was skipped because it is not a valid image.")
        return False
    RequestImage.objects.create(request=req, image=upload)
    return True


@login_required
def post_request(request):
    if request.method == "POST":
        form = RequestForm(request.POST)
        if form.is_valid():
            req = form.save(commit=False)
            req.requester = request.user
            req.save()
            _attach_photo(request, req)
            # Week 9: queue the "compatible donors nearby" emails once the row is committed
            site_url = request.build_absolute_uri("/")
            transaction.on_commit(lambda: notify_matching_donors.delay(req.pk, site_url))
            messages.success(request, "Your blood request has been posted.")
            # lec5: redirect(obj) uses BloodRequest.get_absolute_url()
            return redirect(req)
    else:
        form = RequestForm()
    return render(request, "donors/request_form.html",
                  {"form": form, "title": "Post a blood request"})


@login_required
def edit_request(request, pk):
    req = get_object_or_404(BloodRequest, pk=pk)
    if req.requester != request.user:
        messages.error(request, "You can only edit your own requests.")
        return redirect("request_detail", pk=pk)
    form = EditRequestForm(request.POST or None, instance=req)
    if request.method == "POST" and form.is_valid():
        form.save()
        _attach_photo(request, req)
        messages.success(request, "Request updated.")
        return redirect("request_detail", pk=pk)
    return render(request, "donors/request_form.html", {"form": form, "title": "Edit request", "request_obj": req})


@login_required
def my_requests(request):
    reqs = BloodRequest.objects.filter(requester=request.user)
    stats = {
        "total": reqs.count(),
        "open": reqs.filter(status="open").count(),
        "fulfilled": reqs.filter(status="fulfilled").count(),
    }
    return render(request, "donors/my_requests.html", {"requests": reqs, "stats": stats})


@require_POST
@login_required
def mark_fulfilled(request, pk):
    """Owner marks a request as fulfilled once they've received the blood."""
    req = get_object_or_404(BloodRequest, pk=pk, requester=request.user)
    req.status = "fulfilled"
    req.save(update_fields=["status"])
    messages.success(request, "Marked as fulfilled. Thank you to everyone who helped!")
    return redirect("request_detail", pk=pk)


@require_POST
@login_required
def reopen_request(request, pk):
    """Owner reopens a request if more blood is still needed."""
    req = get_object_or_404(BloodRequest, pk=pk, requester=request.user)
    req.status = "open"
    req.save(update_fields=["status"])
    messages.success(request, "Request reopened — it is visible to donors again.")
    return redirect("request_detail", pk=pk)


@login_required
def delete_request(request, pk):
    """Owner permanently deletes a request (asks for confirmation first)."""
    req = get_object_or_404(BloodRequest, pk=pk, requester=request.user)
    if request.method == "POST":
        req.delete()
        messages.success(request, "Your request was deleted.")
        return redirect("my_requests")
    return render(request, "donors/request_confirm_delete.html", {"request_obj": req})


# ---------------------------------------------------------------------------
# Week 7 — REST API with JSON. Read-only GET endpoints under the "api" URL
# namespace (see donors/api_urls.py). No phone/email is ever exposed.
# ---------------------------------------------------------------------------
def _request_json(request, r):
    return {
        "id": r.id,
        "patient": r.patient,
        "blood_type": r.blood_type.name,
        "hospital": r.hospital,
        "city": r.city,
        "units": r.units,
        "urgency": r.urgency,
        "status": r.status,
        "created_at": r.created_at.isoformat(),
        "url": request.build_absolute_uri(reverse("request_detail", args=[r.id])),
    }


@require_GET
def api_index(request):
    """GET /api/ — lists the available endpoints."""
    return JsonResponse({
        "name": "LifeDrop API",
        "endpoints": {
            "requests": request.build_absolute_uri(reverse("api:requests")),
            "request_detail": request.build_absolute_uri(reverse("api:request_detail", args=[1])),
            "drives": request.build_absolute_uri(reverse("api:drives")),
            "stats": request.build_absolute_uri(reverse("api:stats")),
            "rest_requests (Django REST Framework, CRUD)": request.build_absolute_uri(reverse("api:rest_requests")),
            "graphql (GraphiQL in a browser)": request.build_absolute_uri(reverse("graphql")),
        },
        "filters": {"requests": ["blood_type (e.g. O-)", "city", "status", "limit (1-100)"]},
    })


@require_GET
def api_requests(request):
    """GET /api/requests/?blood_type=O-&city=Windsor&status=open&limit=20"""
    qs = BloodRequest.objects.select_related("blood_type").order_by("-created_at")
    bt = request.GET.get("blood_type", "").strip()
    city = request.GET.get("city", "").strip()
    status = request.GET.get("status", "").strip()
    if bt:
        qs = qs.filter(blood_type__name__iexact=bt)
    if city:
        qs = qs.filter(city__icontains=city)
    if status:
        if status not in dict(BloodRequest.STATUS_CHOICES):
            return JsonResponse({"error": f"Unknown status '{status}'."}, status=400)
        qs = qs.filter(status=status)
    limit = request.GET.get("limit", "50")
    if not limit.isdigit() or not 1 <= int(limit) <= 100:
        return JsonResponse({"error": "limit must be a number from 1 to 100."}, status=400)
    total = qs.count()
    data = [_request_json(request, r) for r in qs[:int(limit)]]
    return JsonResponse({"count": total, "returned": len(data), "results": data})


@require_GET
def api_request_detail(request, pk):
    """GET /api/requests/<id>/ — one request, or a JSON 404."""
    r = BloodRequest.objects.select_related("blood_type").filter(pk=pk).first()
    if r is None:
        return JsonResponse({"error": "Request not found."}, status=404)
    data = _request_json(request, r)
    data["notes"] = r.notes
    data["compatible_donor_types"] = r.blood_type.donor_type_names()
    return JsonResponse(data)


# ---------------------------------------------------------------------------
# Week 7 — the same data through Django REST Framework: full CRUD with
# @api_view, a ModelSerializer and permission_classes.
#   GET  /api/rest/requests/          list (anyone)        POST  create (logged in)
#   GET  /api/rest/requests/<id>/     one request (anyone) PUT/PATCH/DELETE (owner only)
# Log in through the site (session) or send HTTP Basic auth, e.g.
#   curl -u donor_alex:donor1234 -X PATCH -d status=matched .../api/rest/requests/3/
# ---------------------------------------------------------------------------
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedOrReadOnly])
def rest_request_list(request):
    if request.method == "POST":
        serializer = BloodRequestSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            serializer.save(requester=request.user)
            return Response(serializer.data, status=http_status.HTTP_201_CREATED)
        return Response(serializer.errors, status=http_status.HTTP_400_BAD_REQUEST)

    qs = BloodRequest.objects.active().select_related("blood_type", "requester")
    bt = request.query_params.get("blood_type", "").strip()
    if bt:
        qs = qs.filter(blood_type__name__iexact=bt)
    qs = qs.in_city(request.query_params.get("city", ""))
    serializer = BloodRequestSerializer(qs, many=True, context={"request": request})
    return Response(serializer.data)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticatedOrReadOnly])
def rest_request_detail(request, pk):
    req = get_object_or_404(BloodRequest.objects.select_related("blood_type", "requester"), pk=pk)
    if request.method == "GET":
        return Response(BloodRequestSerializer(req, context={"request": request}).data)

    if req.requester != request.user:
        return Response({"detail": "You can only change your own requests."},
                        status=http_status.HTTP_403_FORBIDDEN)
    if request.method == "DELETE":
        req.delete()
        return Response(status=http_status.HTTP_204_NO_CONTENT)
    serializer = BloodRequestSerializer(req, data=request.data, context={"request": request},
                                        partial=request.method == "PATCH")
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=http_status.HTTP_400_BAD_REQUEST)
