"""Shared view helpers (user history via sessions + cookies)."""
from django.utils import timezone

from ..models import UserVisit

RECENT_LIMIT = 8


def track_visit(request):
    """Count a visit for today (DB) for a logged-in user."""
    if request.user.is_authenticated:
        visit, created = UserVisit.objects.get_or_create(
            user=request.user, date=timezone.now().date())
        if not created:
            visit.visit_count += 1
            visit.save(update_fields=["visit_count"])


def remember_recent(request, key, value, limit=RECENT_LIMIT):
    """Push a value to the front of a de-duplicated session list."""
    items = request.session.get(key, [])
    if value in items:
        items.remove(value)
    items.insert(0, value)
    request.session[key] = items[:limit]
    request.session.modified = True


class SafePaginationMixin:
    """ListView mixin: ?page=abc or ?page=999 shows the first / last page
    instead of a 404 (Paginator.get_page does the clamping)."""

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get(self.page_kwarg))
        return paginator, page, page.object_list, page.has_other_pages()
