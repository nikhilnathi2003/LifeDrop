"""LifeDrop views package — one file per member (see GROUP ROLES slide)."""
from .v_sujith import (RequestListView, RequestDetailView,
                       post_request, edit_request, my_requests,
                       mark_fulfilled, reopen_request, delete_request,
                       api_index, api_requests, api_request_detail,
                       rest_request_list, rest_request_detail)
from .v_charan import (upload_images, delete_image, toggle_save,
                       saved_requests, recent_searches, advanced_search,
                       insights, request_gallery, browse_cities, api_stats)
from .v_sneha import (contact, about, team, leave_review, faq, eligibility, drives,
                     book_drive, add_drive, api_drives, drive_bookings,
                     ArticleListView, ArticleDetailView)
from .v_nikhil import (register, profile, upload_card, donor_directory,
                       donor_public, donor_dashboard, leaderboard, account_settings,
                       LifeDropLoginView)
from .v_sai import (send_message, offer_to_donate, guest_donate, inbox,
                    user_history, thread, report_request)

__all__ = [
    # Sujith
    "RequestListView", "RequestDetailView", "post_request", "edit_request",
    "my_requests", "mark_fulfilled", "reopen_request", "delete_request",
    "api_index", "api_requests", "api_request_detail",
    "rest_request_list", "rest_request_detail",
    # Charan
    "upload_images", "delete_image", "toggle_save", "saved_requests",
    "recent_searches", "advanced_search", "insights", "request_gallery", "browse_cities", "api_stats",
    # Sneha
    "contact", "about", "team", "leave_review", "faq", "eligibility", "drives",
    "book_drive", "add_drive", "api_drives", "drive_bookings",
    "ArticleListView", "ArticleDetailView",
    # Nikhil
    "register", "profile", "upload_card", "donor_directory", "donor_public",
    "donor_dashboard", "leaderboard", "account_settings", "LifeDropLoginView",
    # Sai
    "send_message", "offer_to_donate", "guest_donate", "inbox", "user_history",
    "thread", "report_request",
]
