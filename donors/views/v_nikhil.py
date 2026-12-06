"""Nikhil Goud Nathi — register, donor profile, verification, donor directory."""
import datetime

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from ..forms import RegisterForm, DonorProfileForm, DonorVerificationForm
from ..models import DonorProfile, BloodType

DONATION_GAP_DAYS = 56


def _eligibility(profile):
    """Return (is_eligible, next_date) based on the 56-day rule."""
    if not profile.last_donation:
        return True, None
    next_date = profile.last_donation + datetime.timedelta(days=DONATION_GAP_DAYS)
    return timezone.now().date() >= next_date, next_date


REMEMBER_ME_SECONDS = 60 * 60 * 24 * 14     # "Keep me logged in" = 2 weeks
SHORT_SESSION_SECONDS = 60 * 60             # otherwise 1 hour (as in Lab 9)


def _remember_login(request, previous_login):
    """Lab 9 (sessions): keep the previous login time in the session."""
    request.session["last_login"] = previous_login.isoformat() if previous_login else ""
    request.session["login_time"] = timezone.now().isoformat()


class LifeDropLoginView(LoginView):
    """Django's LoginView plus Lab 9 session work: remember the previous login
    time and choose how long the session lasts with set_expiry()."""
    template_name = "registration/login.html"

    def get(self, request, *args, **kwargs):
        # lec10b: test whether the browser accepts cookies (checked on POST)
        request.session.set_test_cookie()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if request.session.test_cookie_worked():
            request.session.delete_test_cookie()
        elif not request.COOKIES:
            # no cookies came back at all: warn, but still try to log in
            messages.warning(request, "Your browser seems to block cookies. "
                                      "LifeDrop needs cookies to keep you logged in.")
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        previous = form.get_user().last_login      # read before login() updates it
        response = super().form_valid(form)
        _remember_login(self.request, previous)
        if self.request.POST.get("remember_me"):
            self.request.session.set_expiry(REMEMBER_ME_SECONDS)
        else:
            self.request.session.set_expiry(SHORT_SESSION_SECONDS)
        return response


def _parse_iso(value):
    try:
        return datetime.datetime.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def register(request):
    if request.user.is_authenticated:
        return redirect("donor_dashboard")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.email = form.cleaned_data["email"]
            user.save()
            DonorProfile.objects.get_or_create(user=user)
            login(request, user)
            _remember_login(request, None)
            messages.success(request, "Welcome to LifeDrop!")
            return redirect("home")
    else:
        form = RegisterForm()
    return render(request, "donors/register.html", {"form": form})


@login_required
def profile(request):
    prof, _ = DonorProfile.objects.get_or_create(user=request.user)
    form = DonorProfileForm(request.POST or None, instance=prof)
    card_form = DonorVerificationForm()
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("profile")
    eligible, next_date = _eligibility(prof)
    return render(request, "donors/profile.html",
                  {"form": form, "card_form": card_form, "profile": prof,
                   "eligible": eligible, "next_date": next_date})


@login_required
def upload_card(request):
    if request.method == "POST":
        form = DonorVerificationForm(request.POST, request.FILES)
        if form.is_valid():
            card = form.save(commit=False)
            card.user = request.user
            card.save()
            messages.success(request, "Donor card uploaded. It will be reviewed shortly.")
        else:
            errors = form.errors.get("donor_card") or ["Please choose a file to upload."]
            messages.error(request, errors[0])
    return redirect("profile")


def donor_directory(request):
    """Browse available donors, filter by blood type and city. Open to guests."""
    donors = (DonorProfile.objects.filter(available=True)
              .select_related("user", "blood_type").order_by("user__username"))
    bt = request.GET.get("blood_type")
    city = request.GET.get("city", "").strip()
    if bt and bt.isdigit():          # ignore bad ids instead of crashing
        donors = donors.filter(blood_type_id=bt)
    if city:
        donors = donors.filter(city__icontains=city)
    return render(request, "donors/donor_directory.html", {
        "donors": donors,
        "blood_types": BloodType.objects.all(),
        "total": donors.count(),
    })


def donor_public(request, username):
    """A public donor profile that anyone can view."""
    user = get_object_or_404(User, username=username)
    prof = get_object_or_404(DonorProfile, user=user)
    eligible, next_date = _eligibility(prof)
    return render(request, "donors/donor_public.html",
                  {"donor": prof, "eligible": eligible, "next_date": next_date})


@login_required
def donor_dashboard(request):
    """A personal hub for the logged-in donor: profile, eligibility, activity."""
    from ..models import BloodRequest, Message
    prof, _ = DonorProfile.objects.get_or_create(user=request.user)
    eligible, next_date = _eligibility(prof)
    my_requests = BloodRequest.objects.filter(requester=request.user)
    offers_made = Message.objects.filter(sender=request.user,
                                         body__icontains="can donate").count()
    saved = len(request.session.get("saved_requests", []))
    # open requests this donor's blood type can help with (city matches first)
    can_help = []
    if prof.blood_type:
        can_help = list(BloodRequest.objects.exclude(status="fulfilled")
                        .exclude(requester=request.user)
                        .filter(blood_type__name__in=prof.blood_type.recipient_type_names())
                        .select_related("blood_type"))
        can_help.sort(key=lambda r: (r.city.lower() != (prof.city or "").lower(),
                                     {"critical": 0, "urgent": 1}.get(r.urgency, 2)))
        can_help = can_help[:6]
    bookings = request.user.drive_bookings.select_related("drive").order_by("drive__date")
    # a friendly donor "level" based on how active they are
    points = (offers_made * 10 + my_requests.count() * 5 + bookings.count() * 15
              + (20 if prof.is_verified else 0))
    if points >= 60:
        level, icon = "Gold donor", "bi-award-fill"
    elif points >= 25:
        level, icon = "Silver donor", "bi-award"
    else:
        level, icon = "New donor", "bi-star"
    return render(request, "donors/dashboard.html", {
        "profile": prof, "eligible": eligible, "next_date": next_date,
        "my_requests": my_requests, "open_count": my_requests.exclude(status="fulfilled").count(),
        "offers_made": offers_made, "saved": saved,
        "level": level, "level_icon": icon, "points": points,
        "can_help": can_help, "bookings": bookings,
        # Lab 9: values read back from the session
        "last_login": _parse_iso(request.session.get("last_login")),
        "login_time": _parse_iso(request.session.get("login_time")),
        "session_expires": request.session.get_expiry_date(),
    })


def leaderboard(request):
    """Top donors ranked by activity points (offers, requests, bookings, verified)."""
    ranked = []
    for p in DonorProfile.objects.select_related("user", "blood_type"):
        offers = p.user.sent_messages.filter(body__icontains="can donate").count()
        posted = p.user.requests.count()
        bookings = p.user.drive_bookings.count()
        points = offers * 10 + posted * 5 + bookings * 15 + (20 if p.is_verified else 0)
        if points:
            ranked.append({"profile": p, "points": points, "offers": offers,
                           "posted": posted, "bookings": bookings, "verified": p.is_verified})
    ranked.sort(key=lambda d: -d["points"])
    return render(request, "donors/leaderboard.html", {"ranked": ranked[:20]})


@login_required
def account_settings(request):
    """Let a user change their account username / email (kept unique)."""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        err = None
        if username and username != request.user.username and \
                User.objects.filter(username=username).exclude(pk=request.user.pk).exists():
            err = "That username is already taken."
        elif email and User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            err = "That email is already used by another account."
        if err:
            messages.error(request, err)
        else:
            if username:
                request.user.username = username
            request.user.email = email
            request.user.save()
            messages.success(request, "Account details updated.")
            return redirect("account_settings")
    return render(request, "donors/account.html")
