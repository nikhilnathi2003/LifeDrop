"""Sujith Chitram — BloodType and BloodRequest."""
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.text import slugify


# Red-cell compatibility: recipient type -> the donor types it can safely receive.
CAN_RECEIVE_FROM = {
    "O-": ["O-"],
    "O+": ["O+", "O-"],
    "A-": ["A-", "O-"],
    "A+": ["A+", "A-", "O+", "O-"],
    "B-": ["B-", "O-"],
    "B+": ["B+", "B-", "O+", "O-"],
    "AB-": ["AB-", "A-", "B-", "O-"],
    "AB+": ["AB+", "AB-", "A+", "A-", "B+", "B-", "O+", "O-"],
}


class BloodType(models.Model):
    """A blood group, e.g. O+, O-, A+, B-."""
    name = models.CharField(max_length=4, unique=True)
    slug = models.SlugField(max_length=10, unique=True, blank=True)

    class Meta:
        app_label = "donors"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            # replace "-" first, otherwise "O+" -> "O-pos" -> "O-negpos"
            self.slug = slugify(self.name.replace("-", "-neg").replace("+", "-pos"))
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    def donor_type_names(self):
        """Blood types that can donate to a patient of this type."""
        return CAN_RECEIVE_FROM.get(self.name, [self.name])

    def recipient_type_names(self):
        """Blood types a donor of this type can give to."""
        return [r for r, donors in CAN_RECEIVE_FROM.items() if self.name in donors]


class BloodRequestQuerySet(models.QuerySet):
    """Custom QuerySet, exposed as the model's Manager (lec4: Managers & QuerySets).
    BloodRequest.objects.active().critical() reads much better in the views."""

    def active(self):
        return self.exclude(status="fulfilled")

    def critical(self):
        return self.filter(urgency="critical")

    def in_city(self, city):
        return self.filter(city__iexact=city.strip()) if city else self

    def for_types(self, names):
        return self.filter(blood_type__name__in=names)


class BloodRequest(models.Model):
    """A request for blood of a certain type at a hospital."""
    URGENCY_CHOICES = [
        ("normal", "Normal"),
        ("urgent", "Urgent"),
        ("critical", "Critical"),
    ]
    STATUS_CHOICES = [
        ("open", "Open"),
        ("matched", "Matched"),
        ("fulfilled", "Fulfilled"),
    ]

    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name="requests")
    blood_type = models.ForeignKey(BloodType, on_delete=models.PROTECT, related_name="requests")
    patient = models.CharField(max_length=120, help_text="Patient name or a short title")
    hospital = models.CharField(max_length=160)
    city = models.CharField(max_length=60)
    # Lab 7/8 style validation on the model itself (also enforced in the admin)
    units = models.PositiveSmallIntegerField(default=1, validators=[
        MinValueValidator(1, "At least one unit is required."),
        MaxValueValidator(20, "Please enter 20 units or fewer.")])
    urgency = models.CharField(max_length=10, choices=URGENCY_CHOICES, default="urgent")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="open")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    objects = BloodRequestQuerySet.as_manager()

    class Meta:
        app_label = "donors"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.blood_type} for {self.patient}"

    def get_absolute_url(self):
        """Lets views call redirect(request_obj) (lec5: redirect() with a model)."""
        return reverse("request_detail", args=[self.pk])
