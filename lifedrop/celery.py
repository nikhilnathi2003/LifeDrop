"""Celery app for LifeDrop (Week 9: distributed task queues).

Workers pick tasks from a message broker (RabbitMQ in docker-compose.yml):
    celery -A lifedrop worker -l info
    celery -A lifedrop beat -l info        # daily drive reminders

With no broker configured (CELERY_TASK_ALWAYS_EAGER=1, the default) every
.delay() call simply runs straight away in the web process, so the project
still works on a laptop with only `python manage.py runserver`.
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "lifedrop.settings")

app = Celery("lifedrop")
# read every CELERY_* setting from settings.py
app.config_from_object("django.conf:settings", namespace="CELERY")
# find tasks.py in each installed app (donors/tasks.py)
app.autodiscover_tasks()
