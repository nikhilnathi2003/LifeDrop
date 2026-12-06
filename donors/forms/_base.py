"""Shared form helper used by every member's forms."""
from django import forms


def bootstrap(fields):
    """Add Bootstrap classes to a set of form fields."""
    for field in fields.values():
        widget = field.widget
        if isinstance(widget, (forms.RadioSelect, forms.CheckboxSelectMultiple,
                               forms.CheckboxInput)):
            css = "form-check-input"          # radio buttons / checkboxes (Labs 7-8)
        elif isinstance(widget, forms.Select):
            css = "form-select"
        else:
            css = "form-control"
        widget.attrs.setdefault("class", css)
