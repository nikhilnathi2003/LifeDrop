"""Sneha Gunturu — contact, about, team, reviews, FAQ, eligibility pages."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required, user_passes_test
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from django.db import IntegrityError, transaction
from django.utils import timezone

from ..forms import ContactForm, ReviewForm, DriveBookingForm, DriveForm
from django.views.generic import DetailView, ListView

from ._helpers import SafePaginationMixin
from ..models import Article, BloodRequest, Review, DonationDrive


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Thanks! We'll get back to you.")
        return redirect("contact")
    return render(request, "donors/contact.html", {"form": form})


def about(request):
    return render(request, "donors/about.html")


def team(request):
    members = [
        ("Sujith Chitram", "Requests, status & fixtures", "BloodType, BloodRequest"),
        ("Venkata Charan Sai Doniparthi", "Search, saved items & uploads", "RequestImage, SearchQuery"),
        ("Sneha Gunturu", "Design, pages, reviews & donation drives", "ContactMessage, Review, DonationDrive, DriveBooking"),
        ("Nikhil Goud Nathi", "Accounts, donor directory & dashboard", "DonorProfile, DonorVerification"),
        ("Sai Srinivas Uppara", "Messaging, guest donation & reports", "Message, UserVisit, GuestOffer, Report"),
    ]
    return render(request, "donors/team.html", {"members": members})


@login_required
def leave_review(request, pk):
    """Leave a star review for the person who posted a request."""
    req = get_object_or_404(BloodRequest, pk=pk)
    target = req.requester
    if target == request.user:
        messages.error(request, "You cannot review yourself.")
        return redirect("request_detail", pk=pk)
    # one review per person: leaving another one updates the old one
    existing = Review.objects.filter(reviewer=request.user, user=target).first()
    if request.method == "POST":
        form = ReviewForm(request.POST, instance=existing)
        if form.is_valid():
            review = form.save(commit=False)
            review.reviewer = request.user
            review.user = target
            review.save()
            messages.success(request, "Review updated." if existing else "Thanks for your review!")
            return redirect("request_detail", pk=pk)
    else:
        form = ReviewForm(instance=existing)
    return render(request, "donors/leave_review.html",
                  {"form": form, "request_obj": req, "target": target, "existing": existing})


def faq(request):
    faqs = [
        ("Who can donate blood?",
         "Most healthy adults aged 17–65 who weigh at least 50 kg can donate. "
         "You can give whole blood once every 56 days."),
        ("Do I need an account to help?",
         "No. Thanks to guest donation you can offer to donate without signing in — "
         "just leave your name and a phone number on any request."),
        ("Is LifeDrop free?",
         "Yes. Posting a request, browsing and offering to donate are all free. "
         "We never charge patients or donors."),
        ("How does the Verified donor badge work?",
         "Upload a photo of your blood donor card on your profile. Once an admin "
         "reviews it, a Verified badge appears next to your name."),
        ("Does donating hurt or take long?",
         "The donation itself takes about 8–10 minutes; the whole visit is around "
         "45 minutes. Most people feel just a quick pinch."),
        ("How soon will someone respond to my request?",
         "Requests are shown to nearby donors immediately, and most posts get a first "
         "offer within a short time, especially for urgent and critical cases."),
    ]
    return render(request, "donors/faq.html", {"faqs": faqs})


def drives(request):
    """Upcoming blood-donation camps (stored in the DB, managed in the admin)."""
    today = timezone.now().date()
    events = (DonationDrive.objects.filter(date__gte=today)
              .prefetch_related("bookings", "blood_types_needed"))
    my_drive_ids = set()
    if request.user.is_authenticated:
        my_drive_ids = set(request.user.drive_bookings.values_list("drive_id", flat=True))
    my_drive_ids |= set(request.session.get("booked_drives", []))
    return render(request, "donors/drives.html", {"events": events, "my_drive_ids": my_drive_ids})


def book_drive(request, pk):
    """Reserve a seat at a drive. Guests just leave a name + email."""
    drive = get_object_or_404(DonationDrive, pk=pk)
    if drive.is_past:
        messages.info(request, "This drive has already taken place.")
        return redirect("drives")
    if drive.slots_left <= 0:
        messages.error(request, "Sorry, this drive is fully booked.")
        return redirect("drives")
    initial = {}
    if request.user.is_authenticated:
        prof = getattr(request.user, "donor_profile", None)
        initial = {"name": request.user.get_full_name() or request.user.username,
                   "email": request.user.email,
                   "phone": prof.phone if prof else ""}
    if request.method == "POST":
        form = DriveBookingForm(request.POST, drive=drive)
        if form.is_valid():
            booking = form.save(commit=False)
            booking.drive = drive
            if request.user.is_authenticated:
                booking.user = request.user
            try:
                # Week 9: one atomic transaction. Lock the drive row, re-check the
                # seats, then save; two people can't take the last seat together.
                with transaction.atomic():
                    locked = DonationDrive.objects.select_for_update().get(pk=drive.pk)
                    if locked.slots_left <= 0:
                        messages.error(request, "Sorry, this drive just filled up.")
                        return redirect("drives")
                    booking.save()
            except IntegrityError:   # double-click / race on the same email
                messages.info(request, "You already have a seat at this drive.")
                return redirect("drives")
            booked = request.session.get("booked_drives", [])
            booked.append(drive.id)
            request.session["booked_drives"] = booked
            messages.success(request, f"Seat reserved at {drive.title} on "
                                      f"{drive.date:%b %d}. See you there, {booking.name}!")
            return redirect("drives")
    else:
        form = DriveBookingForm(initial=initial, drive=drive)
    return render(request, "donors/book_drive.html", {"form": form, "drive": drive})


def eligibility(request):
    """Eligibility checklist + a who-can-give-to-whom compatibility table."""
    checklist = [
        ("Age 17–65", True),
        ("Weigh at least 50 kg", True),
        ("Feeling well and healthy today", True),
        ("At least 56 days since your last whole-blood donation", True),
        ("No cold, flu or fever in the last 2 weeks", True),
    ]
    compatibility = [
        ("O-", ["Everyone (universal donor)"]),
        ("O+", ["O+", "A+", "B+", "AB+"]),
        ("A-", ["A-", "A+", "AB-", "AB+"]),
        ("A+", ["A+", "AB+"]),
        ("B-", ["B-", "B+", "AB-", "AB+"]),
        ("B+", ["B+", "AB+"]),
        ("AB-", ["AB-", "AB+"]),
        ("AB+", ["AB+ only"]),
    ]
    return render(request, "donors/eligibility.html",
                  {"checklist": checklist, "compatibility": compatibility})


def _can_see_bookings(user):
    """Used with user_passes_test (Lab 9): checks a model permission with has_perm."""
    return user.is_active and user.has_perm("donors.view_donationdrive")


@login_required
@permission_required("donors.add_donationdrive", raise_exception=True)   # Week 5 / lec10a
def add_drive(request):
    """Organisers (the "Drive organisers" group, or staff) add a new drive.
    Lab 8 pattern: save(commit=False), then save(), then save_m2m() so the
    ticked blood types are stored too."""
    form = DriveForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        drive = form.save(commit=False)
        drive.save()
        form.save_m2m()                # many-to-many (blood_types_needed)
        messages.success(request, f"Drive “{drive.title}” added.")
        return redirect("drives")
    return render(request, "donors/drive_form.html", {"form": form})


@user_passes_test(_can_see_bookings)
def drive_bookings(request, pk):
    """Organisers see who reserved a seat (names + contact) for one drive."""
    drive = get_object_or_404(DonationDrive.objects.prefetch_related("blood_types_needed"), pk=pk)
    bookings = drive.bookings.select_related("user").order_by("created_at")
    return render(request, "donors/drive_bookings.html", {"drive": drive, "bookings": bookings})


class ArticleListView(SafePaginationMixin, ListView):
    """Week 6 mini-CMS: public list of published articles (generic ListView)."""
    template_name = "donors/article_list.html"
    context_object_name = "articles"
    paginate_by = 6

    def get_queryset(self):
        qs = Article.published.select_related("author")
        cat = self.request.GET.get("category", "")
        if cat in dict(Article.CATEGORY_CHOICES):
            qs = qs.filter(category=cat)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categories"] = Article.CATEGORY_CHOICES
        ctx["current"] = self.request.GET.get("category", "")
        return ctx


class ArticleDetailView(DetailView):
    """One article, looked up by slug. Drafts are hidden from the public."""
    model = Article
    template_name = "donors/article_detail.html"
    context_object_name = "article"

    def get_object(self, queryset=None):
        article = super().get_object(queryset)
        if not article.is_published and not self.request.user.has_perm("donors.change_article"):
            raise Http404("No such article.")       # lec5: raising Http404 by hand
        return article

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["more"] = (Article.published.filter(category=self.object.category)
                       .exclude(pk=self.object.pk)[:3])
        return ctx


@require_GET
def api_drives(request):
    """GET /api/drives/ — upcoming drives as JSON (Week 7: REST + JSON)."""
    today = timezone.now().date()
    drives_qs = (DonationDrive.objects.filter(date__gte=today)
                 .prefetch_related("bookings", "blood_types_needed"))
    data = [{
        "id": d.id,
        "title": d.title,
        "date": d.date.isoformat(),
        "start_time": d.start_time.strftime("%H:%M"),
        "end_time": d.end_time.strftime("%H:%M"),
        "place": d.place,
        "city": d.city,
        "urgency": d.urgency,
        "slots": d.slots,
        "slots_left": d.slots_left,
        "blood_types_needed": [bt.name for bt in d.blood_types_needed.all()],
        "book_url": request.build_absolute_uri(f"/drives/{d.id}/book/"),
    } for d in drives_qs]
    return JsonResponse({"count": len(data), "results": data})
