"""Values made available to every template (navbar search, blood types, counts)."""
from .forms import SearchForm
from .models import BloodType, Message, GuestOffer


def navbar(request):
    unread = 0
    if request.user.is_authenticated:
        unread = Message.objects.filter(receiver=request.user, is_read=False).count()
        unread += GuestOffer.objects.filter(
            request__requester=request.user, is_read=False).count()
    saved_count = len(request.session.get("saved_requests", []))
    return {
        "nav_search_form": SearchForm(),
        "nav_blood_types": BloodType.objects.all(),
        "unread_count": unread,
        "saved_count": saved_count,
    }
