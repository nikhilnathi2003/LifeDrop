"""Nikhil Goud Nathi — RegisterForm, DonorProfileForm, DonorVerificationForm."""
import os

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from ..models import DonorProfile, DonorVerification
from ._base import bootstrap


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)

    def clean_email(self):
        # one account per email, so the password-reset email goes to the right person
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class DonorProfileForm(forms.ModelForm):
    class Meta:
        model = DonorProfile
        fields = ["blood_type", "city", "phone", "last_donation", "available"]
        widgets = {"last_donation": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)

    def clean_last_donation(self):
        date = self.cleaned_data.get("last_donation")
        if date and date > timezone.now().date():
            raise forms.ValidationError("Your last donation can't be in the future.")
        return date


class DonorVerificationForm(forms.ModelForm):
    class Meta:
        model = DonorVerification
        fields = ["donor_card"]

    ALLOWED = (".jpg", ".jpeg", ".png", ".pdf")
    MAX_SIZE = 5 * 1024 * 1024  # 5 MB

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)
        self.fields["donor_card"].widget.attrs["accept"] = ",".join(self.ALLOWED)

    def clean_donor_card(self):
        card = self.cleaned_data.get("donor_card")
        if card:
            if os.path.splitext(card.name)[1].lower() not in self.ALLOWED:
                raise forms.ValidationError("Please upload a JPG, PNG or PDF file.")
            if card.size > self.MAX_SIZE:
                raise forms.ValidationError("The file is too large (max 5 MB).")
        return card
