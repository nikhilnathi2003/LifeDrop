"""Venkata Charan Sai Doniparthi — ImageForm, SearchForm, AdvancedSearchForm."""
from django import forms

from ..models import RequestImage, BloodType
from ._base import bootstrap


class ImageForm(forms.ModelForm):
    class Meta:
        model = RequestImage
        fields = ["image", "caption"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)


class SearchForm(forms.Form):
    """Keyword box plus the blood-type and city filters shown in the navbar."""
    keyword = forms.CharField(required=False, max_length=120)
    blood_type = forms.ModelChoiceField(queryset=BloodType.objects.all(), required=False,
                                        empty_label="All blood types")
    city = forms.CharField(required=False, max_length=60)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)
        self.fields["keyword"].widget.attrs["placeholder"] = "Search hospital, patient…"
        self.fields["city"].widget.attrs["placeholder"] = "City"


class AdvancedSearchForm(forms.Form):
    """The filters on the Advanced search page (a plain forms.Form, read from GET).
    Lab 7: optional fields, labels, min_value / max_value, RadioSelect.
    Lab 8: MultipleChoiceField + CheckboxSelectMultiple (tick several options)."""
    URGENCY_CHOICES = [("critical", "Critical"), ("urgent", "Urgent"), ("normal", "Normal")]
    SORT_CHOICES = [("new", "Newest first"), ("urgency", "Most urgent first")]

    blood_types = forms.ModelMultipleChoiceField(
        queryset=BloodType.objects.all(), required=False,
        widget=forms.CheckboxSelectMultiple, label="Blood types")
    city = forms.CharField(required=False, max_length=60, label="City")
    urgency = forms.MultipleChoiceField(
        choices=URGENCY_CHOICES, required=False,
        widget=forms.CheckboxSelectMultiple, label="Urgency")
    min_units = forms.IntegerField(required=False, min_value=1, max_value=20,
                                   label="At least this many units")
    sort = forms.ChoiceField(choices=SORT_CHOICES, required=False,
                             widget=forms.RadioSelect, label="Sort by")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrap(self.fields)
        self.fields["city"].widget.attrs["placeholder"] = "Any city"
        self.fields["min_units"].widget.attrs["placeholder"] = "Any"
