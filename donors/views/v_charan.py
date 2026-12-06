"""Venkata Charan Sai Doniparthi — image uploads, saved requests, search history."""
import asyncio

from django.contrib import messages
from django.db import connection
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Case, Count, IntegerField, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from ..forms import ImageForm, AdvancedSearchForm
from ..models import BloodRequest, RequestImage, SearchQuery, BloodType, DonorProfile


@login_required
def upload_images(request, pk):
    req = get_object_or_404(BloodRequest, pk=pk, requester=request.user)
    if request.method == "POST":
        form = ImageForm(request.POST, request.FILES)
        if form.is_valid():
            img = form.save(commit=False)
            img.request = req
            img.save()
            messages.success(request, "Photo added.")
            return redirect("request_detail", pk=pk)
    else:
        form = ImageForm()
    return render(request, "donors/upload_images.html", {"form": form, "request_obj": req})


@require_POST
@login_required
def delete_image(request, pk):
    """Owner removes a photo from one of their requests."""
    img = get_object_or_404(RequestImage, pk=pk, request__requester=request.user)
    req_pk = img.request_id
    img.delete()
    messages.success(request, "Photo removed.")
    return redirect("request_detail", pk=req_pk)


@require_POST
def toggle_save(request, pk):
    """Bookmark / un-bookmark a request. Works for guests too (session based)."""
    get_object_or_404(BloodRequest, pk=pk)
    saved = request.session.get("saved_requests", [])
    if pk in saved:
        saved.remove(pk)
        messages.info(request, "Removed from your saved requests.")
    else:
        saved.insert(0, pk)
        messages.success(request, "Saved. Find it under 'Saved requests'.")
    request.session["saved_requests"] = saved
    request.session.modified = True
    # only bounce back to a page on this site (never an outside URL)
    back = request.META.get("HTTP_REFERER")
    if back and url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()},
                                                require_https=request.is_secure()):
        return redirect(back)
    return redirect("request_detail", pk=pk)


def saved_requests(request):
    """Show the requests the visitor bookmarked (kept in the session)."""
    saved_ids = request.session.get("saved_requests", [])
    reqs = list(BloodRequest.objects.filter(id__in=saved_ids).select_related("blood_type"))
    reqs.sort(key=lambda r: saved_ids.index(r.id))
    return render(request, "donors/saved_requests.html", {"requests": reqs})


def advanced_search(request):
    """A fuller search page driven by AdvancedSearchForm (GET): several blood types
    and urgencies can be ticked at once, plus city, minimum units and sort order."""
    data = request.GET.copy()
    if data.get("blood_type") and not data.get("blood_types"):   # "Most searched" chips
        data.setlist("blood_types", [data["blood_type"]])
    form = AdvancedSearchForm(data or None)
    qs = BloodRequest.objects.exclude(status="fulfilled").select_related("blood_type")
    sort = "new"
    if form.is_bound and form.is_valid():
        cd = form.cleaned_data
        if cd["blood_types"]:
            qs = qs.filter(blood_type__in=cd["blood_types"])
        if cd["city"]:
            qs = qs.filter(city__icontains=cd["city"].strip())
        if cd["urgency"]:
            qs = qs.filter(urgency__in=cd["urgency"])
        if cd["min_units"]:
            qs = qs.filter(units__gte=cd["min_units"])
        sort = cd["sort"] or "new"
    elif form.is_bound:
        qs = qs.none()                       # show the errors, not wrong results
    if sort == "urgency":
        qs = qs.annotate(rank=Case(
            When(urgency="critical", then=0),
            When(urgency="urgent", then=1),
            default=2, output_field=IntegerField())).order_by("rank", "-created_at")
    else:
        qs = qs.order_by("-created_at")
    if not form.is_bound:
        form = AdvancedSearchForm(initial={"sort": "new"})
    popular = (SearchQuery.objects.filter(blood_type__isnull=False)
               .values("blood_type", "blood_type__name").annotate(n=Count("id")).order_by("-n")[:6])
    return render(request, "donors/advanced_search.html", {
        "form": form, "results": qs, "popular": popular, "total": qs.count(),
    })


def recent_searches(request):
    """A page of the searches run recently (DB for members, session for all)."""
    db_searches = []
    if request.user.is_authenticated:
        db_searches = (SearchQuery.objects.filter(user=request.user)
                       .select_related("blood_type")[:20])
    session_searches = request.session.get("recent_searches", [])
    return render(request, "donors/recent_searches.html",
                  {"db_searches": db_searches, "session_searches": session_searches})


def open_requests_by_city(blood_type_name):
    """Week 6 (SQL injection): one raw SQL query, written the SAFE way.

    The user's value is passed as a parameter (%s + a list), so the database
    driver quotes it. Never build the SQL with an f-string or "+":
        f"... WHERE t.name = '{blood_type_name}'"   <- injectable
    Returns [(city, number_of_requests, total_units), ...].
    """
    sql = (
        "SELECT r.city, COUNT(*) AS n, SUM(r.units) AS units "
        "FROM donors_bloodrequest r "
        "JOIN donors_bloodtype t ON t.id = r.blood_type_id "
        "WHERE t.name = %s AND r.status <> %s "
        "GROUP BY r.city ORDER BY n DESC, r.city"
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, [blood_type_name, "fulfilled"])
        return cursor.fetchall()


def insights(request):
    """Community insights — which blood types and cities need blood most, and what
    people are searching for. Built from aggregates over BloodRequest + SearchQuery."""
    active = BloodRequest.objects.active()
    by_type = list(active.values("blood_type__name").annotate(n=Count("id")).order_by("-n"))
    by_city = list(active.values("city").annotate(n=Count("id")).order_by("-n")[:8])
    by_urgency = [(u.title(), active.filter(urgency=u).count())
                  for u in ("critical", "urgent", "normal")]
    popular_searches = list(SearchQuery.objects.filter(blood_type__isnull=False)
                            .values("blood_type__name").annotate(n=Count("id")).order_by("-n")[:6])
    max_type = max((r["n"] for r in by_type), default=1)
    max_city = max((r["n"] for r in by_city), default=1)
    totals = {
        "requests": BloodRequest.objects.count(),
        "open": active.count(),
        "fulfilled": BloodRequest.objects.filter(status="fulfilled").count(),
        "donors": DonorProfile.objects.filter(available=True).count(),
        "searches": SearchQuery.objects.count(),
    }
    # Week 6: parameterised raw SQL (see open_requests_by_city)
    blood_types = BloodType.objects.all()
    pick_type = request.GET.get("type", "").strip()
    if pick_type not in {t.name for t in blood_types}:
        pick_type = ""
    type_cities = open_requests_by_city(pick_type) if pick_type else []
    return render(request, "donors/insights.html", {
        "blood_types": blood_types, "pick_type": pick_type, "type_cities": type_cities,
        "by_type": by_type, "by_city": by_city, "by_urgency": by_urgency,
        "popular_searches": popular_searches,
        "max_type": max_type or 1, "max_city": max_city or 1, "totals": totals,
    })


def request_gallery(request, pk):
    """A photo gallery of every image attached to a request (requisition slips, etc.)."""
    req = get_object_or_404(BloodRequest, pk=pk)
    return render(request, "donors/gallery.html",
                  {"request_obj": req, "images": req.images.all()})


def browse_cities(request):
    """Browse open requests grouped by city — pick a city to see its requests."""
    active = BloodRequest.objects.exclude(status="fulfilled")
    cities = list(active.values("city").annotate(n=Count("id")).order_by("-n"))
    selected = request.GET.get("city", "").strip()
    reqs = []
    if selected:
        reqs = (active.filter(city__iexact=selected)
                .select_related("blood_type").order_by("-created_at"))
    return render(request, "donors/browse_cities.html",
                  {"cities": cities, "selected": selected, "reqs": reqs})


@require_GET
async def api_stats(request):
    """GET /api/stats/ — live community numbers as JSON.

    Week 8 (asynchronous programming): an *async* Django view. The four counts
    are independent, so asyncio.gather() runs them concurrently with Django's
    async ORM (acount) instead of one after another. The Insights page calls
    this endpoint with fetch() to refresh its numbers (Week 7: consuming an API).
    """
    active = BloodRequest.objects.exclude(status="fulfilled")
    total, open_count, fulfilled, donors = await asyncio.gather(
        BloodRequest.objects.acount(),
        active.acount(),
        BloodRequest.objects.filter(status="fulfilled").acount(),
        DonorProfile.objects.filter(available=True).acount(),
    )
    by_type = [row async for row in
               active.values("blood_type__name").annotate(n=Count("id")).order_by("-n")]
    return JsonResponse({
        "requests": total, "open": open_count, "fulfilled": fulfilled, "donors": donors,
        "open_by_blood_type": {row["blood_type__name"]: row["n"] for row in by_type},
    })
