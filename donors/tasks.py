"""Sai Srinivas Uppara: background jobs with Celery (Week 8 + Week 9).

Each function is a Celery task: views call task.delay(...) to put a message on
the queue and return at once; a worker process runs the task later. When
CELERY_TASK_ALWAYS_EAGER is on (the default, no broker) .delay() runs it inline.
"""
import datetime
from concurrent.futures import ThreadPoolExecutor

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from .models import BloodRequest, DonationDrive, DonorProfile

DONATION_GAP_DAYS = 56


def _from_email():
    return getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@lifedrop.app")


@shared_task(bind=True, max_retries=3, default_retry_delay=30, ignore_result=True)
def send_email_task(self, to_email, subject, body):
    """Send one email; if the mail server is down, retry up to 3 times."""
    try:
        send_mail(subject, body, _from_email(), [to_email])
    except Exception as exc:          # noqa: BLE001 (any SMTP error -> retry)
        raise self.retry(exc=exc)


def _send_quietly(message):
    to_email, subject, body = message
    try:
        return send_mail(subject, body, _from_email(), [to_email], fail_silently=True)
    except Exception:                 # noqa: BLE001
        return 0


def matching_donors(req):
    """Available donors in the request's city whose blood type can give to it
    and who have not donated in the last 56 days. Never the requester."""
    cutoff = timezone.now().date() - datetime.timedelta(days=DONATION_GAP_DAYS)
    return (DonorProfile.objects
            .filter(available=True, city__iexact=req.city,
                    blood_type__name__in=req.blood_type.donor_type_names())
            .exclude(user=req.requester)
            .exclude(user__email="")
            .exclude(last_donation__gt=cutoff)
            .select_related("user"))


@shared_task(ignore_result=True)
def notify_matching_donors(request_id, site_url="http://127.0.0.1:8000"):
    """New urgent/critical request -> email every compatible donor nearby.

    Week 8 (parallel programming): the emails are I/O-bound, so they go out
    side by side on a ThreadPoolExecutor instead of one after another.
    (ProcessPoolExecutor is for CPU-heavy work; sending mail is not.)
    Returns how many donors were emailed.
    """
    req = BloodRequest.objects.select_related("blood_type", "requester").filter(pk=request_id).first()
    if req is None or req.status == "fulfilled" or req.urgency == "normal":
        return 0
    link = site_url.rstrip("/") + reverse("request_detail", args=[req.pk])
    messages = [
        (d.user.email,
         f"LifeDrop: {req.blood_type} blood needed in {req.city}",
         f"Hi {d.user.first_name or d.user.username},\n\n"
         f"A {req.get_urgency_display().lower()} request for {req.blood_type} blood was just posted "
         f"at {req.hospital}, {req.city}. Your blood type can help.\n\n"
         f"See the request and offer to donate: {link}\n\n"
         "You get this email because you are marked as available on LifeDrop.")
        for d in matching_donors(req)
    ]
    if not messages:
        return 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        sent = sum(pool.map(_send_quietly, messages))
    return sent


@shared_task(ignore_result=True)
def send_drive_reminders():
    """Run once a day (Celery beat or the send_drive_reminders command):
    remind everyone booked on a drive that takes place tomorrow."""
    tomorrow = timezone.now().date() + datetime.timedelta(days=1)
    count = 0
    for drive in DonationDrive.objects.filter(date=tomorrow).prefetch_related("bookings"):
        for b in drive.bookings.all():
            count += _send_quietly((
                b.email, f"Reminder: {drive.title} is tomorrow",
                f"Hi {b.name},\n\nThis is a reminder that you booked a seat at {drive.title} "
                f"tomorrow ({drive.date:%A, %B %d}) from {drive.start_time:%H:%M} at "
                f"{drive.place}, {drive.city}.\n\nPlease eat well and drink water before you come. "
                "Thank you!\n\nLifeDrop"))
    return count
