from django.contrib import admin

from .models import (Article, BloodType, BloodRequest, RequestImage, SearchQuery,
                     ContactMessage, Review, DonorProfile, DonorVerification,
                     Message, UserVisit, GuestOffer, Report, DonationDrive, DriveBooking)


# lec11: admin site titles
admin.site.site_header = "LifeDrop administration"
admin.site.site_title = "LifeDrop admin"
admin.site.index_title = "Manage requests, donors, drives and articles"


class RequestImageInline(admin.StackedInline):
    """lec11: StackedInline (one block per photo); DriveBookingInline below is a TabularInline."""
    model = RequestImage
    extra = 1


@admin.register(BloodType)
class BloodTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):
    list_display = ("patient", "blood_type", "hospital", "city", "units", "urgency", "status", "created_at")
    list_filter = ("blood_type", "urgency", "status", "city")
    search_fields = ("patient", "hospital", "notes")
    date_hierarchy = "created_at"
    # Lab 10: group the edit-form fields onto lines
    fields = [("patient", "blood_type", "units"), ("hospital", "city"),
              ("urgency", "status"), "requester", "notes", "created_at"]
    inlines = [RequestImageInline]
    actions = ["mark_fulfilled"]

    @admin.action(description="Mark selected requests as fulfilled")
    def mark_fulfilled(self, request, queryset):
        n = queryset.update(status="fulfilled")
        self.message_user(request, f"{n} request(s) marked as fulfilled.")


@admin.register(DonorVerification)
class DonorVerificationAdmin(admin.ModelAdmin):
    list_display = ("user", "status", "submitted_at")
    list_filter = ("status",)
    actions = ["approve_selected", "reject_selected"]

    @admin.action(description="Approve selected donor cards")
    def approve_selected(self, request, queryset):
        n = queryset.update(status="approved")
        self.message_user(request, f"{n} donor card(s) approved.")

    @admin.action(description="Reject selected donor cards")
    def reject_selected(self, request, queryset):
        n = queryset.update(status="rejected")
        self.message_user(request, f"{n} donor card(s) rejected.")


@admin.register(DonorProfile)
class DonorProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "blood_type", "city", "available", "last_donation")
    list_filter = ("blood_type", "available", "city")
    search_fields = ("user__username", "city", "phone")
    # lec11: fieldsets split the edit form into titled sections
    fieldsets = [
        (None, {"fields": ["user", "blood_type"]}),
        ("Contact", {"fields": [("city", "phone")]}),
        ("Donation status", {"fields": ["available", "last_donation"],
                             "description": "Donors can give again 56 days after the last donation."}),
    ]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("user", "reviewer", "rating", "created_at")
    list_filter = ("rating",)
    fields = [("reviewer", "user"), ("rating", "created_at"), "comment"]


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "created_at")
    search_fields = ("subject", "name", "email", "message")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("sender", "receiver", "request", "is_read", "created_at")
    list_filter = ("is_read",)
    search_fields = ("sender__username", "receiver__username", "body")


@admin.register(SearchQuery)
class SearchQueryAdmin(admin.ModelAdmin):
    list_display = ("keyword", "blood_type", "user", "date")
    list_filter = ("blood_type",)


@admin.register(UserVisit)
class UserVisitAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "visit_count")


admin.site.register(RequestImage)


@admin.register(GuestOffer)
class GuestOfferAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email", "blood_type", "request", "created_at")
    list_filter = ("blood_type", "created_at")
    search_fields = ("name", "phone", "email")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("request", "reason", "reporter", "resolved", "created_at")
    list_filter = ("reason", "resolved")
    actions = ["mark_resolved"]

    @admin.action(description="Mark selected reports as resolved")
    def mark_resolved(self, request, queryset):
        n = queryset.update(resolved=True)
        self.message_user(request, f"{n} report(s) resolved.")


class DriveBookingInline(admin.TabularInline):
    model = DriveBooking
    extra = 0


@admin.register(DonationDrive)
class DonationDriveAdmin(admin.ModelAdmin):
    list_display = ("title", "date", "city", "slots", "booked_count", "total_types", "urgency")
    list_filter = ("urgency", "city", "blood_types_needed")
    # Lab 10: fields grouped onto lines; the many-to-many uses a two-box picker
    fields = ["title", ("date", "start_time", "end_time"), ("place", "city"),
              ("slots", "urgency"), "blood_types_needed", "description"]
    filter_horizontal = ("blood_types_needed",)
    inlines = [DriveBookingInline]

    @admin.display(description="Booked")
    def booked_count(self, obj):
        return obj.bookings.count()


@admin.register(DriveBooking)
class DriveBookingAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "drive", "user", "created_at")
    list_filter = ("drive",)
    search_fields = ("name", "email")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Week 6 mini-CMS: staff write and publish articles shown at /learn/."""
    list_display = ("title", "category", "author", "is_published", "created_at")
    list_display_links = ("title",)
    list_editable = ("is_published",)
    list_filter = ("category", "is_published")
    search_fields = ("title", "summary", "body")
    prepopulated_fields = {"slug": ("title",)}
    date_hierarchy = "created_at"
    fieldsets = [
        ("Article", {"fields": ["title", "slug", ("category", "author")]}),
        ("Content", {"fields": ["summary", "body"]}),
        ("Publishing", {"fields": ["is_published", "created_at"], "classes": ["collapse"]}),
    ]
    actions = ["publish", "unpublish"]

    @admin.action(description="Publish selected articles")
    def publish(self, request, queryset):
        n = queryset.update(is_published=True)
        self.message_user(request, f"{n} article(s) published.")

    @admin.action(description="Unpublish selected articles (back to draft)")
    def unpublish(self, request, queryset):
        n = queryset.update(is_published=False)
        self.message_user(request, f"{n} article(s) moved back to draft.")

    def save_model(self, request, obj, form, change):
        if not obj.author_id:
            obj.author = request.user
        super().save_model(request, obj, form, change)
