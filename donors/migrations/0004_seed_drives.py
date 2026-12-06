"""Seed the four donation drives that used to be hard-coded in the drives view."""
import datetime

from django.db import migrations

DRIVES = [
    ("University of Windsor Blood Drive", datetime.date(2026, 12, 5), "10:00", "16:00",
     "CAW Student Centre", "Windsor", 40, "urgent"),
    ("Erie Shores Community Camp", datetime.date(2026, 12, 12), "09:00", "14:00",
     "Erie Shores HealthCare", "Leamington", 25, "normal"),
    ("Holiday Critical-Stock Drive", datetime.date(2026, 12, 20), "08:00", "18:00",
     "Windsor Regional Hospital", "Windsor", 60, "critical"),
    ("New Year Donor Meetup", datetime.date(2027, 1, 3), "11:00", "15:00",
     "Downtown Windsor Library", "Windsor", 30, "normal"),
]


def seed(apps, schema_editor):
    Drive = apps.get_model("donors", "DonationDrive")
    if Drive.objects.exists():
        return
    for title, date, start, end, place, city, slots, urgency in DRIVES:
        Drive.objects.create(
            title=title, date=date,
            start_time=datetime.time.fromisoformat(start),
            end_time=datetime.time.fromisoformat(end),
            place=place, city=city, slots=slots, urgency=urgency)


def unseed(apps, schema_editor):
    apps.get_model("donors", "DonationDrive").objects.filter(
        title__in=[d[0] for d in DRIVES]).delete()


class Migration(migrations.Migration):
    dependencies = [("donors", "0003_drives_reports")]
    operations = [migrations.RunPython(seed, unseed)]
