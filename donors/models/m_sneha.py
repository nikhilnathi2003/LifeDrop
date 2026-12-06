"""Sneha Gunturu — ContactMessage, Review, DonationDrive, DriveBooking, Article (mini-CMS)."""
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from django.contrib.auth.models import User
from django.utils import timezone


class ContactMessage(models.Model):
    """A message sent through the Contact Us page."""
    name = models.CharField(max_length=80)
    email = models.EmailField()
    subject = models.CharField(max_length=120)
    message = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "donors"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} ({self.name})"


class Review(models.Model):
    """Feedback one user leaves for another after a donation."""
    RATING_CHOICES = [(i, f"{i} star" + ("s" if i != 1 else "")) for i in range(1, 6)]

    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_written")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_received")
    rating = models.PositiveSmallIntegerField(choices=RATING_CHOICES, default=5)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "donors"
        ordering = ["-created_at"]
        unique_together = [("reviewer", "user")]     # lec4 Meta: one review per person

    def __str__(self):
        return f"{self.rating}* for {self.user.username} by {self.reviewer.username}"


class DonationDrive(models.Model):
    """A blood-donation camp/event. Admins add these in the admin site."""
    URGENCY_CHOICES = [("normal", "Normal"), ("urgent", "Urgent"), ("critical", "Critical")]

    title = models.CharField(max_length=120)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    place = models.CharField(max_length=160)
    city = models.CharField(max_length=60, default="Windsor")
    slots = models.PositiveIntegerField(default=30)
    urgency = models.CharField(max_length=10, choices=URGENCY_CHOICES, default="normal")
    description = models.TextField(blank=True)
    # Lab 4/8: many-to-many — a drive can call for several blood types
    blood_types_needed = models.ManyToManyField("donors.BloodType", blank=True,
                                                related_name="drives")

    class Meta:
        app_label = "donors"
        ordering = ["date", "start_time"]

    def __str__(self):
        return f"{self.title} ({self.date})"

    def get_absolute_url(self):
        return reverse("book_drive", args=[self.pk])

    @property
    def booked(self):
        return self.bookings.count()

    @property
    def slots_left(self):
        return max(self.slots - self.booked, 0)

    def total_types(self):
        """Used as a column in the admin list (Lab 10: model method in list_display)."""
        return self.blood_types_needed.count()
    total_types.short_description = "Types needed"

    @property
    def is_past(self):
        return self.date < timezone.now().date()


class DriveBooking(models.Model):
    """A seat reserved at a donation drive (members or guests)."""
    drive = models.ForeignKey(DonationDrive, on_delete=models.CASCADE, related_name="bookings")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="drive_bookings")
    name = models.CharField(max_length=80)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "donors"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["drive", "email"],
                                               name="one_booking_per_email_per_drive")]

    def __str__(self):
        return f"{self.name} @ {self.drive.title}"



class TimeStampedModel(models.Model):
    """Abstract base class (lec4: model inheritance). It has no table of its own;
    every model that inherits it gets created_at / updated_at columns."""
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PublishedArticleManager(models.Manager):
    """Second manager: Article.published.all() only returns live articles."""
    def get_queryset(self):
        return super().get_queryset().filter(is_published=True)


class Article(TimeStampedModel):
    """Mini-CMS (Week 6): donation tips, stories and news written by staff in the
    admin and shown on the public Learn pages."""
    CATEGORY_CHOICES = [("tips", "Donor tips"), ("stories", "Stories"), ("news", "News")]

    title = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    category = models.CharField(max_length=10, choices=CATEGORY_CHOICES, default="tips")
    summary = models.CharField(max_length=240)
    body = models.TextField()
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="articles")
    is_published = models.BooleanField(default=True)

    objects = models.Manager()               # default manager (admin sees everything)
    published = PublishedArticleManager()    # public pages use this one

    class Meta:
        app_label = "donors"
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:150] or "article"
            slug, n = base, 2
            while Article.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("article_detail", args=[self.slug])
