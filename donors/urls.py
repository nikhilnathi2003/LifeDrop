from django.urls import path

from . import views

urlpatterns = [
    # Sujith: requests
    path("", views.RequestListView.as_view(), name="home"),
    path("request/<int:pk>/", views.RequestDetailView.as_view(), name="request_detail"),
    path("post/", views.post_request, name="post_request"),
    path("request/<int:pk>/edit/", views.edit_request, name="edit_request"),
    path("my-requests/", views.my_requests, name="my_requests"),
    path("request/<int:pk>/fulfill/", views.mark_fulfilled, name="mark_fulfilled"),
    path("request/<int:pk>/reopen/", views.reopen_request, name="reopen_request"),
    path("request/<int:pk>/delete/", views.delete_request, name="delete_request"),

    # Charan: uploads, saved items, search history
    path("request/<int:pk>/photos/", views.upload_images, name="upload_images"),
    path("photo/<int:pk>/delete/", views.delete_image, name="delete_image"),
    path("request/<int:pk>/save/", views.toggle_save, name="toggle_save"),
    path("saved/", views.saved_requests, name="saved_requests"),
    path("recent-searches/", views.recent_searches, name="recent_searches"),
    path("search/", views.advanced_search, name="advanced_search"),
    path("insights/", views.insights, name="insights"),
    path("cities/", views.browse_cities, name="browse_cities"),
    path("request/<int:pk>/gallery/", views.request_gallery, name="request_gallery"),

    # Sai Srinivas: messaging, guest donation, inbox, history
    path("request/<int:pk>/message/", views.send_message, name="send_message"),
    path("request/<int:pk>/donate/", views.offer_to_donate, name="offer_to_donate"),
    path("request/<int:pk>/guest-donate/", views.guest_donate, name="guest_donate"),
    path("inbox/", views.inbox, name="inbox"),
    path("history/", views.user_history, name="user_history"),
    path("messages/<str:username>/", views.thread, name="thread"),
    path("request/<int:pk>/report/", views.report_request, name="report_request"),

    # Sneha: pages, reviews, FAQ, eligibility
    path("contact/", views.contact, name="contact"),
    path("about/", views.about, name="about"),
    path("team/", views.team, name="team"),
    path("request/<int:pk>/review/", views.leave_review, name="leave_review"),
    path("faq/", views.faq, name="faq"),
    path("eligibility/", views.eligibility, name="eligibility"),
    path("drives/", views.drives, name="drives"),
    path("drives/<int:pk>/book/", views.book_drive, name="book_drive"),
    path("drives/new/", views.add_drive, name="add_drive"),
    path("drives/<int:pk>/bookings/", views.drive_bookings, name="drive_bookings"),
    path("learn/", views.ArticleListView.as_view(), name="article_list"),
    path("learn/<slug:slug>/", views.ArticleDetailView.as_view(), name="article_detail"),

    # Nikhil: accounts, donor directory
    path("register/", views.register, name="register"),
    path("profile/", views.profile, name="profile"),
    path("profile/upload-card/", views.upload_card, name="upload_card"),
    path("donors/", views.donor_directory, name="donor_directory"),
    path("leaderboard/", views.leaderboard, name="leaderboard"),
    path("account/", views.account_settings, name="account_settings"),
    path("dashboard/", views.donor_dashboard, name="donor_dashboard"),
    path("donor/<str:username>/", views.donor_public, name="donor_public"),
]
