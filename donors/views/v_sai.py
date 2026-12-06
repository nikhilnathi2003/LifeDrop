"""Sai Srinivas Uppara — messaging, guest donation, inbox and user history."""
import threading

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import MessageForm, GuestOfferForm, ReportForm
from ..models import BloodRequest, Message, GuestOffer, UserVisit, SearchQuery


def _send_email(to_email, subject, body):
    try:
        send_mail(subject, body,
                  getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@lifedrop.app"),
                  [to_email], fail_silently=True)
    except Exception:
        pass


def _notify(to_email, subject, body):
    """Email a requester that someone has offered. Never breaks the view.

    Week 8 (parallel / asynchronous programming): the email is sent on a
    background thread so the donor's page loads straight away instead of
    waiting for the mail server. Returns the thread (or None) so tests can join it.
    """
    if not to_email:
        return None
    if not getattr(settings, "CELERY_TASK_ALWAYS_EAGER", True):
        # Week 9: a real broker is configured -> queue it for a Celery worker
        from ..tasks import send_email_task
        send_email_task.delay(to_email, subject, body)
        return None
    if not getattr(settings, "EMAIL_IN_BACKGROUND", True):
        _send_email(to_email, subject, body)
        return None
    worker = threading.Thread(target=_send_email, args=(to_email, subject, body),
                              name="lifedrop-email", daemon=True)
    worker.start()
    return worker


@login_required
def send_message(request, pk):
    req = get_object_or_404(BloodRequest, pk=pk)
    if req.requester == request.user:
        messages.error(request, "You cannot message your own request.")
        return redirect("request_detail", pk=pk)
    if request.method == "POST":
        form = MessageForm(request.POST)
        if form.is_valid():
            msg = form.save(commit=False)
            msg.sender = request.user
            msg.receiver = req.requester
            msg.request = req
            msg.save()
            messages.success(request, "Message sent to the requester.")
    return redirect("request_detail", pk=pk)


@require_POST
@login_required
def offer_to_donate(request, pk):
    req = get_object_or_404(BloodRequest, pk=pk)
    if req.requester == request.user:
        messages.error(request, "This is your own request.")
        return redirect("request_detail", pk=pk)
    if req.status == "fulfilled":
        messages.info(request, "This request has already been fulfilled — thank you!")
        return redirect("request_detail", pk=pk)
    # don't spam the family if the button is clicked twice
    if Message.objects.filter(sender=request.user, request=req,
                              body__icontains="can donate").exists():
        messages.info(request, "You've already offered to donate for this request.")
        return redirect("request_detail", pk=pk)
    Message.objects.create(sender=request.user, receiver=req.requester, request=req,
                           body=f"Hi, I can donate {req.blood_type} blood. Please contact me.")
    _notify(req.requester.email,
            f"{request.user.username} offered to donate for {req.patient}",
            f"{request.user.username} can donate {req.blood_type} blood. "
            "Open your LifeDrop inbox to reply.")
    messages.success(request, "Thank you! The requester has been notified of your offer.")
    return redirect("request_detail", pk=pk)


def guest_donate(request, pk):
    """GA requirement: a guest can offer to donate WITHOUT signing in.

    No @login_required — anyone can reach this. A signed-in user is nudged to
    use the one-click offer instead, but guests just leave a name and phone.
    """
    req = get_object_or_404(BloodRequest, pk=pk)
    if req.status == "fulfilled":
        messages.info(request, "This request has already been fulfilled — thank you for wanting to help!")
        return redirect("request_detail", pk=pk)
    if request.method == "POST":
        form = GuestOfferForm(request.POST)
        if form.is_valid():
            offer = form.save(commit=False)
            offer.request = req
            offer.save()
            _notify(req.requester.email,
                    f"New donation offer for {req.patient}",
                    f"{offer.name} has offered to donate {req.blood_type} blood.\n"
                    f"Contact: {offer.phone or offer.email}\n"
                    f"Note: {offer.message or '(none)'}")
            messages.success(
                request,
                f"Thank you, {offer.name}! The family has your details and will "
                "reach out. You just helped without even making an account.")
            return redirect("request_detail", pk=pk)
    else:
        # pre-fill the blood type with the one the request needs
        form = GuestOfferForm(initial={"blood_type": req.blood_type_id})
    return render(request, "donors/guest_donate.html", {"form": form, "request_obj": req})


@login_required
def inbox(request):
    """Messages received/sent, plus guest offers on the user's own requests."""
    received = (Message.objects.filter(receiver=request.user)
                .select_related("sender", "request").order_by("-created_at"))
    sent = (Message.objects.filter(sender=request.user)
            .select_related("receiver", "request").order_by("-created_at"))
    guest_offers = (GuestOffer.objects.filter(request__requester=request.user)
                    .select_related("request", "blood_type").order_by("-created_at"))
    # load them first so the page can still show which ones were new ...
    received, guest_offers = list(received), list(guest_offers)
    # ... then mark everything addressed to me as read
    Message.objects.filter(receiver=request.user, is_read=False).update(is_read=True)
    GuestOffer.objects.filter(request__requester=request.user, is_read=False).update(is_read=True)
    return render(request, "donors/inbox.html",
                  {"received": received, "sent": sent, "guest_offers": guest_offers})


@login_required
def thread(request, username):
    """A full conversation between the logged-in user and another user, with reply."""
    other = get_object_or_404(User, username=username)
    if other == request.user:
        messages.info(request, "That's you! Pick someone from your inbox to chat with.")
        return redirect("inbox")
    if request.method == "POST":
        form = MessageForm(request.POST)
        if form.is_valid():
            msg = form.save(commit=False)
            msg.sender = request.user
            msg.receiver = other
            msg.save()
            return redirect("thread", username=username)
    else:
        form = MessageForm()
    msgs = Message.objects.filter(
        Q(sender=request.user, receiver=other) | Q(sender=other, receiver=request.user)
    ).select_related("sender", "request").order_by("created_at")
    Message.objects.filter(sender=other, receiver=request.user, is_read=False).update(is_read=True)
    return render(request, "donors/thread.html",
                  {"other": other, "msgs": msgs, "form": form})


@login_required
def user_history(request):
    """Sessions + cookies + DB history: visits per day, recently viewed, searches."""
    visits = UserVisit.objects.filter(user=request.user).order_by("-date")[:14]
    viewed_ids = request.session.get("recently_viewed", [])
    recently_viewed = list(BloodRequest.objects.filter(id__in=viewed_ids)
                           .select_related("blood_type"))
    # keep them in the order they were viewed
    recently_viewed.sort(key=lambda r: viewed_ids.index(r.id))
    recent_searches = request.session.get("recent_searches", [])
    first_visit = request.COOKIES.get("first_visit")
    return render(request, "donors/history.html", {
        "visits": visits,
        "recently_viewed": recently_viewed,
        "recent_searches": recent_searches,
        "first_visit": first_visit,
    })


def report_request(request, pk):
    """Anyone (guest or member) can flag a request as spam/fake/duplicate."""
    req = get_object_or_404(BloodRequest, pk=pk)
    reported = request.session.get("reported_requests", [])
    if req.id in reported:
        messages.info(request, "You've already reported this request. Thanks for keeping LifeDrop safe.")
        return redirect("request_detail", pk=pk)
    if request.user.is_authenticated and req.requester == request.user:
        messages.error(request, "You can't report your own request.")
        return redirect("request_detail", pk=pk)
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.request = req
            if request.user.is_authenticated:
                report.reporter = request.user
            report.save()
            reported.append(req.id)
            request.session["reported_requests"] = reported
            messages.success(request, "Thanks — our admins will review this request.")
            return redirect("request_detail", pk=pk)
    else:
        form = ReportForm()
    return render(request, "donors/report_request.html", {"form": form, "request_obj": req})
