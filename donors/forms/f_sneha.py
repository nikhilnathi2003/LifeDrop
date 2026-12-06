"""Sneha Gunturu — ContactForm, ReviewForm."""
from django import forms

from django.utils import timezone

from ..models import ContactMessage, Review, DriveBooking, DonationDrive, BloodType
from ._base import bootstrap


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "comment"]
        # Lab 8: rating shown as radio buttons, custom labels in Meta
        widgets = {"rating": forms.RadioSelect,
                   "comment": forms.Textarea(attrs={"rows": 3})}
        labels = {"rating": "Rating: 1 (poor) to 5 (excellent)", "comment": "Comment"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rating"].choices = Review.RATING_CHOICES
        bootstrap(self.fields)

    def clean_rating(self):
        rating = self.cleaned_data.get("rating")
        if rating is None or not 1 <= int(rating) <= 5:
            raise forms.ValidationError("You must enter a rating between 1 and 5!")
        return rating


class DriveBookingForm(forms.ModelForm):
    """Reserve a seat at a donation drive — works for guests and members."""
    class Meta:
        model = DriveBooking
        fields = ["name", "email", "phone"]

    def __init__(self, *args, drive=None, **kwargs):
        self.drive = drive
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)
        self.fields["phone"].required = False
        self.fields["name"].widget.attrs["placeholder"] = "Your full name"
        self.fields["email"].widget.attrs["placeholder"] = "you@example.com"
        self.fields["phone"].widget.attrs["placeholder"] = "Mobile (optional)"

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if self.drive and self.drive.bookings.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email already has a seat at this drive.")
        return email


class DriveForm(forms.ModelForm):
    """Staff-only form to organise a new drive. blood_types_needed is a
    many-to-many field shown as checkboxes (Lab 8: CheckboxSelectMultiple)."""
    class Meta:
        model = DonationDrive
        fields = ["title", "date", "start_time", "end_time", "place", "city",
                  "slots", "urgency", "blood_types_needed", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
            "urgency": forms.RadioSelect,
            "blood_types_needed": forms.CheckboxSelectMultiple,
            "description": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {"slots": "Number of seats", "blood_types_needed": "Blood types most needed"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["urgency"].choices = DonationDrive.URGENCY_CHOICES
        bootstrap(self.fields)

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date < timezone.now().date():
            raise forms.ValidationError("A new drive can't be in the past.")
        return date

    def clean_slots(self):
        slots = self.cleaned_data["slots"]
        if not 1 <= slots <= 500:
            raise forms.ValidationError("Seats must be between 1 and 500.")
        return slots

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_time"), cleaned.get("end_time")
        if start and end and end <= start:
            self.add_error("end_time", "The drive must end after it starts.")
        return cleaned
