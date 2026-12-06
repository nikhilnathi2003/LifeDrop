"""python manage.py send_drive_reminders  (Sai: a scheduled job without Celery beat,
e.g. run daily from cron). Celery beat runs the same task in docker-compose."""
from django.core.management.base import BaseCommand

from donors.tasks import send_drive_reminders


class Command(BaseCommand):
    help = "Email a reminder to everyone booked on a donation drive that takes place tomorrow."

    def handle(self, *args, **options):
        sent = send_drive_reminders()
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} drive reminder(s)."))
