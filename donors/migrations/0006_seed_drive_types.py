"""Data migration: tag the seeded drives with the blood types they need most."""
from django.db import migrations

NEEDS = {
    "University of Windsor Blood Drive": ["O-", "O+", "A+"],
    "Erie Shores Community Camp": ["B+", "AB+"],
    "Holiday Critical-Stock Drive": ["O-", "A-", "B-", "AB-"],
    "New Year Donor Meetup": ["O+", "A+"],
}


def tag(apps, schema_editor):
    Drive = apps.get_model("donors", "DonationDrive")
    BloodType = apps.get_model("donors", "BloodType")
    # On a brand-new database the blood types arrive later from the fixture
    # (initial_data.json), which carries the same tags — so nothing to do here.
    for title, names in NEEDS.items():
        types = list(BloodType.objects.filter(name__in=names))
        for drive in Drive.objects.filter(title__startswith=title):
            drive.blood_types_needed.add(*types)


def untag(apps, schema_editor):
    Drive = apps.get_model("donors", "DonationDrive")
    for drive in Drive.objects.filter(title__in=list(NEEDS)):
        drive.blood_types_needed.clear()


class Migration(migrations.Migration):
    dependencies = [("donors", "0005_lab_features")]
    operations = [migrations.RunPython(tag, untag)]
