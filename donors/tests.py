from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import BloodType, BloodRequest, Message, UserVisit


class LifeDropTests(TestCase):
    def setUp(self):
        self.o_pos = BloodType.objects.create(name="O+", slug="o-pos")
        self.requester = User.objects.create_user("req", password="pw12345pw")
        self.donor = User.objects.create_user("donor", password="pw12345pw")
        self.req = BloodRequest.objects.create(
            requester=self.requester, blood_type=self.o_pos, patient="Test patient",
            hospital="City Hospital", city="Windsor", units=2, urgency="urgent")

    def test_guest_can_browse_home(self):
        r = self.client.get(reverse("home"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Test patient")

    def test_search_filters_by_city(self):
        self.assertContains(self.client.get(reverse("home"), {"city": "Windsor"}), "Test patient")
        self.assertNotContains(self.client.get(reverse("home"), {"city": "Toronto"}), "Test patient")

    def test_missing_request_returns_404(self):
        self.assertEqual(self.client.get(reverse("request_detail", args=[9999])).status_code, 404)

    def test_guest_cannot_post(self):
        r = self.client.get(reverse("post_request"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r.url)

    def test_member_can_post_request(self):
        self.client.login(username="req", password="pw12345pw")
        self.client.post(reverse("post_request"), {
            "patient": "New patient", "blood_type": self.o_pos.id, "hospital": "ER",
            "city": "Windsor", "units": 1, "urgency": "normal", "status": "open", "notes": ""})
        self.assertEqual(BloodRequest.objects.filter(patient="New patient").count(), 1)

    def test_offer_to_donate_creates_message(self):
        self.client.login(username="donor", password="pw12345pw")
        self.client.post(reverse("offer_to_donate", args=[self.req.id]))
        self.assertEqual(Message.objects.filter(receiver=self.requester).count(), 1)

    def test_empty_message_rejected(self):
        self.client.login(username="donor", password="pw12345pw")
        self.client.post(reverse("send_message", args=[self.req.id]), {"body": "   "})
        self.assertEqual(Message.objects.filter(body__contains="   ").count(), 0)

    def test_visit_is_tracked(self):
        self.client.login(username="donor", password="pw12345pw")
        self.client.get(reverse("home"))
        self.assertEqual(UserVisit.objects.filter(user=self.donor).count(), 1)


from .models import (GuestOffer, Review, DonorProfile, RequestImage, SearchQuery,
                     DonorVerification, Report, DonationDrive, DriveBooking)


class FeatureTests(TestCase):
    """Covers the newer features: guest donation, saved items, reviews, dashboard."""

    def setUp(self):
        self.bt = BloodType.objects.create(name="A+", slug="a-pos")
        self.owner = User.objects.create_user("owner", email="owner@uw.ca", password="pw12345pw")
        self.helper = User.objects.create_user("helper", email="helper@uw.ca", password="pw12345pw")
        DonorProfile.objects.create(user=self.helper, blood_type=self.bt, city="Windsor", available=True)
        self.req = BloodRequest.objects.create(
            requester=self.owner, blood_type=self.bt, patient="Alex",
            hospital="General", city="Windsor", units=1, urgency="critical")

    # --- GA requirement: guest donation without an account ---
    def test_guest_can_offer_without_account(self):
        r = self.client.post(reverse("guest_donate", args=[self.req.id]),
                             {"name": "Guest Donor", "phone": "5195551234", "email": "", "message": "glad to help"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(GuestOffer.objects.filter(request=self.req, name="Guest Donor").count(), 1)

    def test_guest_offer_requires_contact(self):
        self.client.post(reverse("guest_donate", args=[self.req.id]),
                         {"name": "No Contact", "phone": "", "email": "", "message": ""})
        self.assertEqual(GuestOffer.objects.filter(name="No Contact").count(), 0)

    def test_guest_offer_accepts_email_only(self):
        self.client.post(reverse("guest_donate", args=[self.req.id]),
                         {"name": "Email Guest", "phone": "", "email": "e@g.ca", "message": ""})
        self.assertEqual(GuestOffer.objects.filter(name="Email Guest").count(), 1)

    def test_owner_sees_guest_offer(self):
        GuestOffer.objects.create(request=self.req, name="Sam", phone="5190001111")
        self.client.login(username="owner", password="pw12345pw")
        self.assertContains(self.client.get(reverse("inbox")), "Sam")

    # --- saved requests (session) ---
    def test_toggle_save_uses_session(self):
        self.client.post(reverse("toggle_save", args=[self.req.id]))
        self.assertIn(self.req.id, self.client.session.get("saved_requests", []))
        self.assertContains(self.client.get(reverse("saved_requests")), "Alex")

    # --- status management ---
    def test_owner_can_mark_fulfilled(self):
        self.client.login(username="owner", password="pw12345pw")
        self.client.post(reverse("mark_fulfilled", args=[self.req.id]))
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, "fulfilled")

    def test_non_owner_cannot_fulfill(self):
        self.client.login(username="helper", password="pw12345pw")
        self.assertEqual(self.client.post(reverse("mark_fulfilled", args=[self.req.id])).status_code, 404)

    # --- reviews ---
    def test_member_can_leave_review(self):
        self.client.login(username="helper", password="pw12345pw")
        self.client.post(reverse("leave_review", args=[self.req.id]), {"rating": 5, "comment": "Great"})
        self.assertEqual(Review.objects.filter(user=self.owner, reviewer=self.helper).count(), 1)

    # --- donor directory + public profile + dashboard ---
    def test_donor_directory_lists_available_donor(self):
        self.assertContains(self.client.get(reverse("donor_directory")), "helper")

    def test_public_donor_profile(self):
        self.assertEqual(self.client.get(reverse("donor_public", args=["helper"])).status_code, 200)

    def test_dashboard_requires_login(self):
        self.assertIn("/login/", self.client.get(reverse("donor_dashboard")).url)

    def test_dashboard_renders_for_member(self):
        self.client.login(username="helper", password="pw12345pw")
        self.assertEqual(self.client.get(reverse("donor_dashboard")).status_code, 200)

    # --- advanced search ---
    def test_advanced_search_filters_by_urgency(self):
        self.assertContains(self.client.get(reverse("advanced_search"), {"urgency": "critical"}), "Alex")
        self.assertNotContains(self.client.get(reverse("advanced_search"), {"urgency": "normal"}), "Alex")

    # --- auth / register ---
    def test_register_creates_user_and_profile(self):
        self.client.post(reverse("register"), {
            "username": "brandnew", "email": "b@n.ca",
            "password1": "Str0ngPass!99", "password2": "Str0ngPass!99"})
        self.assertTrue(User.objects.filter(username="brandnew").exists())
        self.assertTrue(DonorProfile.objects.filter(user__username="brandnew").exists())

    # --- messaging thread ---
    def test_thread_reply(self):
        self.client.login(username="helper", password="pw12345pw")
        self.client.post(reverse("thread", args=["owner"]), {"body": "Hello owner"})
        self.assertEqual(Message.objects.filter(sender=self.helper, receiver=self.owner).count(), 1)

    # --- drives / faq / eligibility render ---
    def test_info_pages_render(self):
        for name in ("drives", "faq", "eligibility", "team", "about", "contact"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


class BugFixTests(TestCase):
    """Regression tests for the bugs found in the final review."""

    def setUp(self):
        self.bt = BloodType.objects.create(name="B-", slug="b-neg")
        self.owner = User.objects.create_user("owner", email="owner@uw.ca", password="pw12345pw")
        self.helper = User.objects.create_user("helper", email="helper@uw.ca", password="pw12345pw")
        self.req = BloodRequest.objects.create(
            requester=self.owner, blood_type=self.bt, patient="Jordan",
            hospital="General", city="Windsor", units=1, urgency="urgent")

    def test_blood_type_slug(self):
        self.assertEqual(BloodType.objects.create(name="O+").slug, "o-pos")
        self.assertEqual(BloodType.objects.create(name="AB-").slug, "ab-neg")

    def test_bad_blood_type_filter_does_not_crash(self):
        for url in ("home", "advanced_search", "donor_directory"):
            for bad in ("abc", "99999"):
                r = self.client.get(reverse(url), {"blood_type": bad})
                self.assertEqual(r.status_code, 200, f"{url} {bad}")

    def test_search_is_logged_once(self):
        self.client.get(reverse("home"), {"keyword": "Jordan"})
        self.assertEqual(SearchQuery.objects.filter(keyword="Jordan").count(), 1)

    def test_pagination_keeps_filters(self):
        for i in range(10):
            BloodRequest.objects.create(requester=self.owner, blood_type=self.bt, patient=f"P{i}",
                                        hospital="H", city="Windsor", units=1)
        r = self.client.get(reverse("home"), {"city": "Windsor"})
        self.assertContains(r, "city=Windsor&amp;page=2")

    def test_status_changes_need_post(self):
        self.client.login(username="owner", password="pw12345pw")
        self.assertEqual(self.client.get(reverse("mark_fulfilled", args=[self.req.id])).status_code, 405)
        self.assertEqual(self.client.get(reverse("toggle_save", args=[self.req.id])).status_code, 405)

    def test_toggle_save_ignores_outside_referer(self):
        r = self.client.post(reverse("toggle_save", args=[self.req.id]), HTTP_REFERER="https://evil.example/")
        self.assertEqual(r.url, reverse("request_detail", args=[self.req.id]))

    def test_offer_is_not_duplicated(self):
        self.client.login(username="helper", password="pw12345pw")
        self.client.post(reverse("offer_to_donate", args=[self.req.id]))
        self.client.post(reverse("offer_to_donate", args=[self.req.id]))
        self.assertEqual(Message.objects.filter(sender=self.helper, request=self.req).count(), 1)

    def test_no_offers_on_fulfilled_request(self):
        self.req.status = "fulfilled"
        self.req.save()
        self.client.post(reverse("guest_donate", args=[self.req.id]), {"name": "Late", "phone": "5195551234"})
        self.assertFalse(GuestOffer.objects.filter(name="Late").exists())

    def test_cannot_message_yourself(self):
        self.client.login(username="helper", password="pw12345pw")
        self.client.post(reverse("thread", args=["helper"]), {"body": "me"})
        self.assertFalse(Message.objects.filter(sender=self.helper, receiver=self.helper).exists())

    def test_review_is_updated_not_duplicated(self):
        self.client.login(username="helper", password="pw12345pw")
        self.client.post(reverse("leave_review", args=[self.req.id]), {"rating": 3, "comment": "ok"})
        self.client.post(reverse("leave_review", args=[self.req.id]), {"rating": 5, "comment": "great"})
        self.assertEqual(Review.objects.filter(reviewer=self.helper, user=self.owner).count(), 1)
        self.assertEqual(Review.objects.get(reviewer=self.helper).rating, 5)

    def test_register_rejects_duplicate_email(self):
        self.client.post(reverse("register"), {
            "username": "copycat", "email": "OWNER@uw.ca",
            "password1": "Str0ngPass!99", "password2": "Str0ngPass!99"})
        self.assertFalse(User.objects.filter(username="copycat").exists())

    def test_last_donation_cannot_be_future(self):
        from datetime import date, timedelta
        self.client.login(username="helper", password="pw12345pw")
        self.client.post(reverse("profile"), {"city": "Windsor", "available": "on",
                                              "last_donation": date.today() + timedelta(days=5)})
        self.assertIsNone(DonorProfile.objects.get(user=self.helper).last_donation)

    def test_donor_card_rejects_bad_file_type(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.login(username="helper", password="pw12345pw")
        self.client.post(reverse("upload_card"),
                         {"donor_card": SimpleUploadedFile("virus.exe", b"MZ...")})
        self.assertFalse(DonorVerification.objects.filter(user=self.helper).exists())


class NewFeatureTests(TestCase):
    """Delete request, matching donors, reports, drive bookings, password change."""

    def setUp(self):
        import datetime
        self.o_neg = BloodType.objects.create(name="O-")
        self.a_pos = BloodType.objects.create(name="A+")
        self.owner = User.objects.create_user("owner", email="owner@uw.ca", password="pw12345pw")
        self.donor = User.objects.create_user("donor", email="donor@uw.ca", password="pw12345pw")
        DonorProfile.objects.create(user=self.donor, blood_type=self.o_neg, city="Windsor", available=True)
        self.req = BloodRequest.objects.create(
            requester=self.owner, blood_type=self.a_pos, patient="Riley",
            hospital="General", city="Windsor", units=1, urgency="critical")
        self.drive = DonationDrive.objects.create(
            title="Test Drive", date=datetime.date.today() + datetime.timedelta(days=3),
            start_time=datetime.time(9), end_time=datetime.time(12), place="Hall", slots=1)

    def test_compatibility_rules(self):
        self.assertIn("O-", self.a_pos.donor_type_names())
        self.assertNotIn("B+", self.a_pos.donor_type_names())
        self.assertEqual(len(self.o_neg.recipient_type_names()), 8)

    def test_owner_sees_matching_donor(self):
        self.client.login(username="owner", password="pw12345pw")
        r = self.client.get(reverse("request_detail", args=[self.req.id]))
        self.assertIn(self.donor, [d.user for d in r.context["matching_donors"]])

    def test_dashboard_lists_requests_donor_can_help(self):
        self.client.login(username="donor", password="pw12345pw")
        r = self.client.get(reverse("donor_dashboard"))
        self.assertIn(self.req, r.context["can_help"])

    def test_owner_can_delete_request(self):
        self.client.login(username="owner", password="pw12345pw")
        self.assertEqual(self.client.get(reverse("delete_request", args=[self.req.id])).status_code, 200)
        self.client.post(reverse("delete_request", args=[self.req.id]))
        self.assertFalse(BloodRequest.objects.filter(id=self.req.id).exists())

    def test_other_user_cannot_delete_request(self):
        self.client.login(username="donor", password="pw12345pw")
        self.assertEqual(self.client.post(reverse("delete_request", args=[self.req.id])).status_code, 404)
        self.assertTrue(BloodRequest.objects.filter(id=self.req.id).exists())

    def test_guest_can_report_once(self):
        url = reverse("report_request", args=[self.req.id])
        self.client.post(url, {"reason": "spam", "details": ""})
        self.client.post(url, {"reason": "spam", "details": ""})
        self.assertEqual(Report.objects.filter(request=self.req).count(), 1)

    def test_report_other_needs_details(self):
        self.client.post(reverse("report_request", args=[self.req.id]), {"reason": "other", "details": ""})
        self.assertFalse(Report.objects.exists())

    def test_guest_books_drive_and_full_drive_is_blocked(self):
        url = reverse("book_drive", args=[self.drive.id])
        self.client.post(url, {"name": "Guest", "email": "g@x.ca"})
        self.assertEqual(DriveBooking.objects.filter(drive=self.drive).count(), 1)
        Client = type(self.client)
        Client().post(url, {"name": "Late", "email": "late@x.ca"})   # only 1 slot
        self.assertEqual(DriveBooking.objects.filter(drive=self.drive).count(), 1)
        self.assertEqual(Client().get(url).status_code, 302)        # full: no booking form

    def test_same_email_cannot_book_twice(self):
        self.drive.slots = 5
        self.drive.save()
        url = reverse("book_drive", args=[self.drive.id])
        self.client.post(url, {"name": "A", "email": "same@x.ca"})
        self.client.post(url, {"name": "B", "email": "SAME@x.ca"})
        self.assertEqual(DriveBooking.objects.filter(drive=self.drive).count(), 1)

    def test_member_booking_links_user(self):
        self.client.login(username="donor", password="pw12345pw")
        self.client.post(reverse("book_drive", args=[self.drive.id]), {"name": "donor", "email": "donor@uw.ca"})
        self.assertEqual(DriveBooking.objects.get().user, self.donor)

    def test_password_change(self):
        self.client.login(username="donor", password="pw12345pw")
        self.client.post(reverse("password_change"), {
            "old_password": "pw12345pw", "new_password1": "N3wPass!word9", "new_password2": "N3wPass!word9"})
        self.assertTrue(User.objects.get(username="donor").check_password("N3wPass!word9"))

    def test_login_redirects_to_next(self):
        r = self.client.post(reverse("login") + "?next=/dashboard/",
                             {"username": "donor", "password": "pw12345pw", "next": "/dashboard/"})
        self.assertEqual(r.url, "/dashboard/")

    def test_logged_in_user_skips_register(self):
        self.client.login(username="donor", password="pw12345pw")
        self.assertEqual(self.client.get(reverse("register")).url, reverse("donor_dashboard"))

    def test_seeded_drives_exist(self):
        # the 0004 data migration seeds the four demo drives
        self.assertGreaterEqual(DonationDrive.objects.exclude(title="Test Drive").count(), 4)


class BalanceFeatureTests(TestCase):
    """Features added to even out contribution: Charan insights/gallery, Nikhil leaderboard/account."""
    def setUp(self):
        self.bt = BloodType.objects.create(name="Q+", slug="q-pos")
        self.u = User.objects.create_user("bal_u", email="bal@uw.ca", password="pw12345pw")
        DonorProfile.objects.create(user=self.u, blood_type=self.bt, city="Windsor", available=True)
        self.req = BloodRequest.objects.create(requester=self.u, blood_type=self.bt,
            patient="BalPat", hospital="H", city="Windsor", units=1, urgency="urgent")

    def test_insights_page(self):
        r = self.client.get(reverse("insights"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Most-needed blood types")

    def test_request_gallery(self):
        self.assertEqual(self.client.get(reverse("request_gallery", args=[self.req.id])).status_code, 200)

    def test_leaderboard(self):
        self.assertEqual(self.client.get(reverse("leaderboard")).status_code, 200)

    def test_account_requires_login(self):
        self.assertIn("/login/", self.client.get(reverse("account_settings")).url)

    def test_account_updates_email(self):
        self.client.login(username="bal_u", password="pw12345pw")
        self.client.post(reverse("account_settings"), {"username": "bal_u", "email": "new@uw.ca"})
        self.u.refresh_from_db()
        self.assertEqual(self.u.email, "new@uw.ca")

    def test_account_rejects_duplicate_email(self):
        User.objects.create_user("taken", email="taken@uw.ca", password="x")
        self.client.login(username="bal_u", password="pw12345pw")
        self.client.post(reverse("account_settings"), {"username": "bal_u", "email": "taken@uw.ca"})
        self.u.refresh_from_db()
        self.assertNotEqual(self.u.email, "taken@uw.ca")

    def test_browse_cities(self):
        r = self.client.get(reverse("browse_cities"), {"city": "Windsor"})
        self.assertEqual(r.status_code, 200)


class CourseLabFeatureTests(TestCase):
    """Features added to cover the COMP 8347 labs and lectures (Labs 4-10, Weeks 7-10)."""

    def setUp(self):
        import datetime
        from .models import DonationDrive
        self.o_neg = BloodType.objects.create(name="O-", slug="o-neg")
        self.a_pos = BloodType.objects.create(name="A+", slug="a-pos")
        self.owner = User.objects.create_user("owner", email="owner@example.com", password="pw12345pw")
        self.member = User.objects.create_user("member", password="pw12345pw")
        self.staff = User.objects.create_user("staffer", password="pw12345pw", is_staff=True)
        # lec10a: drive organisers get their permissions from a Group (made in migration 0008)
        from django.contrib.auth.models import Group
        self.staff.groups.add(Group.objects.get(name="Drive organisers"))
        self.req = BloodRequest.objects.create(
            requester=self.owner, blood_type=self.o_neg, patient="LabPatient",
            hospital="Windsor Regional", city="Windsor", units=3, urgency="critical")
        self.req2 = BloodRequest.objects.create(
            requester=self.owner, blood_type=self.a_pos, patient="OtherPatient",
            hospital="General", city="Toronto", units=1, urgency="normal")
        self.drive = DonationDrive.objects.create(
            title="Lab Drive", date=datetime.date.today() + datetime.timedelta(days=5),
            start_time=datetime.time(9), end_time=datetime.time(15), place="Hall", slots=10)
        self.drive.blood_types_needed.add(self.o_neg)

    # ---- Lab 7/8: RadioSelect, labels, validation messages
    def test_report_form_uses_radio_buttons_without_blank(self):
        self.client.login(username="member", password="pw12345pw")
        r = self.client.get(reverse("report_request", args=[self.req.id]))
        self.assertContains(r, 'type="radio"')
        self.assertNotContains(r, "---------")
        self.assertContains(r, "What is wrong with this request?")

    def test_review_rating_radio_and_range_message(self):
        from .forms import ReviewForm
        self.assertIn('type="radio"', str(ReviewForm()["rating"]))
        form = ReviewForm(data={"rating": 7, "comment": "x"})
        self.assertFalse(form.is_valid())
        self.assertIn("rating", form.errors)

    def test_request_form_meta_labels(self):
        from .forms import RequestForm
        self.assertEqual(RequestForm().fields["units"].label, "Units needed")

    def test_units_model_validators(self):
        from django.core.exceptions import ValidationError
        self.req.units = 25
        with self.assertRaises(ValidationError):
            self.req.full_clean()

    # ---- Lab 7/8: forms.Form with checkboxes, MultipleChoiceField, min_value, RadioSelect
    def test_advanced_search_multi_select(self):
        url = reverse("advanced_search")
        r = self.client.get(url, {"blood_types": [self.o_neg.id, self.a_pos.id]})
        self.assertContains(r, "LabPatient")
        self.assertContains(r, "OtherPatient")
        r = self.client.get(url, {"urgency": ["critical"]})
        self.assertContains(r, "LabPatient")
        self.assertNotContains(r, "OtherPatient")
        r = self.client.get(url, {"min_units": 2})
        self.assertContains(r, "LabPatient")
        self.assertNotContains(r, "OtherPatient")
        self.assertContains(self.client.get(url), 'type="checkbox"')

    def test_advanced_search_bad_input_is_safe(self):
        r = self.client.get(reverse("advanced_search"), {"min_units": 0, "blood_types": "abc"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "0 matching")
        r = self.client.get(reverse("advanced_search"), {"blood_type": self.a_pos.id})   # old chip link
        self.assertContains(r, "OtherPatient")
        self.assertNotContains(r, "LabPatient")

    # ---- Lab 4/8 + Lab 9 + lec10a: many-to-many, save_m2m, permission_required + Groups
    def test_only_drive_organisers_can_add_drive(self):
        url = reverse("add_drive")
        self.assertEqual(self.client.get(url).status_code, 302)               # guest -> login
        self.client.login(username="member", password="pw12345pw")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 403)                                  # no permission
        self.assertContains(r, "only for drive organisers", status_code=403)  # templates/403.html
        self.assertNotContains(self.client.get(reverse("drives")), "Organise a drive")
        self.client.login(username="staffer", password="pw12345pw")
        self.assertEqual(self.client.get(url).status_code, 200)               # in the group
        self.assertContains(self.client.get(reverse("drives")), "Organise a drive")

    def test_add_drive_saves_many_to_many(self):
        import datetime
        from .models import DonationDrive
        self.client.login(username="staffer", password="pw12345pw")
        day = (datetime.date.today() + datetime.timedelta(days=9)).isoformat()
        r = self.client.post(reverse("add_drive"), {
            "title": "M2M Drive", "date": day, "start_time": "09:00", "end_time": "12:00",
            "place": "Gym", "city": "Windsor", "slots": 20, "urgency": "urgent",
            "blood_types_needed": [self.o_neg.id, self.a_pos.id], "description": ""})
        self.assertEqual(r.status_code, 302)
        d = DonationDrive.objects.get(title="M2M Drive")
        self.assertEqual(d.total_types(), 2)
        self.assertContains(self.client.get(reverse("drives")), "Most needed")

    def test_add_drive_validation(self):
        import datetime
        self.client.login(username="staffer", password="pw12345pw")
        past = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        r = self.client.post(reverse("add_drive"), {
            "title": "Bad", "date": past, "start_time": "12:00", "end_time": "09:00",
            "place": "Gym", "city": "Windsor", "slots": 0, "urgency": "normal"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "can&#x27;t be in the past")
        self.assertContains(r, "must end after it starts")
        self.assertContains(r, "between 1 and 500")

    # ---- Lab 9: sessions — set_expiry + last login kept in the session
    def test_login_sets_session_expiry_and_last_login(self):
        from .views.v_nikhil import REMEMBER_ME_SECONDS, SHORT_SESSION_SECONDS
        url = reverse("login")
        self.client.post(url, {"username": "member", "password": "pw12345pw"})
        self.assertEqual(self.client.session.get_expiry_age(), SHORT_SESSION_SECONDS)
        self.assertEqual(self.client.session["last_login"], "")          # first login
        r = self.client.get(reverse("donor_dashboard"))
        self.assertContains(r, "first login")
        self.client.logout()
        self.client.post(url, {"username": "member", "password": "pw12345pw", "remember_me": "on"})
        self.assertEqual(self.client.session.get_expiry_age(), REMEMBER_ME_SECONDS)
        self.assertNotEqual(self.client.session["last_login"], "")
        self.assertContains(self.client.get(reverse("donor_dashboard")), "previous login was")

    def test_bad_login_still_rejected(self):
        r = self.client.post(reverse("login"), {"username": "member", "password": "nope"})
        self.assertContains(r, "Wrong username or password")
        self.assertNotIn("last_login", self.client.session)

    # ---- Week 7: REST API (JSON) under the "api" namespace
    def test_api_namespace_and_index(self):
        self.assertEqual(reverse("api:requests"), "/api/requests/")
        r = self.client.get(reverse("api:index"))
        self.assertEqual(r["Content-Type"], "application/json")
        self.assertIn("requests", r.json()["endpoints"])
        self.assertContains(self.client.get(reverse("home")), 'href="/api/"')

    def test_api_requests_filters_and_hides_contact(self):
        data = self.client.get(reverse("api:requests"), {"blood_type": "o-"}).json()
        self.assertEqual(data["count"], 1)
        item = data["results"][0]
        self.assertEqual(item["patient"], "LabPatient")
        self.assertNotIn("email", item)
        self.assertNotIn("phone", item)
        self.assertEqual(self.client.get(reverse("api:requests"), {"limit": "abc"}).status_code, 400)
        self.assertEqual(self.client.get(reverse("api:requests"), {"status": "zzz"}).status_code, 400)

    def test_api_request_detail_and_404(self):
        r = self.client.get(reverse("api:request_detail", args=[self.req.id]))
        self.assertEqual(r.json()["blood_type"], "O-")
        self.assertIn("O-", r.json()["compatible_donor_types"])
        r = self.client.get(reverse("api:request_detail", args=[99999]))
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["error"], "Request not found.")

    def test_api_is_read_only(self):
        self.assertEqual(self.client.post(reverse("api:requests")).status_code, 405)

    def test_api_drives_lists_m2m_types(self):
        data = self.client.get(reverse("api:drives")).json()
        mine = next(d for d in data["results"] if d["title"] == "Lab Drive")
        self.assertEqual(mine["blood_types_needed"], ["O-"])
        self.assertEqual(mine["slots_left"], 10)

    # ---- Week 8: async view with asyncio.gather + background-thread email
    def test_async_stats_endpoint(self):
        import inspect
        from .views import api_stats
        self.assertTrue(inspect.iscoroutinefunction(api_stats))
        data = self.client.get(reverse("api:stats")).json()
        self.assertEqual(data["requests"], 2)
        self.assertEqual(data["open_by_blood_type"]["O-"], 1)
        self.assertContains(self.client.get(reverse("insights")), "/api/stats/")

    def test_offer_email_sent_on_background_thread(self):
        from django.core import mail
        from .views import v_sai
        worker = v_sai._notify("owner@example.com", "Subject", "Body")
        self.assertIsNotNone(worker)
        worker.join(timeout=5)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["owner@example.com"])
        with self.settings(EMAIL_IN_BACKGROUND=False):
            self.assertIsNone(v_sai._notify("owner@example.com", "S", "B"))
        self.assertEqual(len(mail.outbox), 2)


class ChapterFeatureTests(TestCase):
    """Week 4-10 chapter topics added for the defence: managers, get_absolute_url,
    mini-CMS, Groups/permissions, test cookie, DRF, GraphQL, raw SQL, Celery."""

    def setUp(self):
        import datetime
        from .models import DonationDrive, DonorProfile
        self.o_neg = BloodType.objects.create(name="O-", slug="o-neg")
        self.a_pos = BloodType.objects.create(name="A+", slug="a-pos")
        self.owner = User.objects.create_user("owner", email="owner@example.com", password="pw12345pw")
        self.other = User.objects.create_user("other", email="other@example.com", password="pw12345pw")
        self.req = BloodRequest.objects.create(
            requester=self.owner, blood_type=self.o_neg, patient="ChapterPatient",
            hospital="Windsor Regional", city="Windsor", units=2, urgency="critical")
        self.done = BloodRequest.objects.create(
            requester=self.owner, blood_type=self.a_pos, patient="DonePatient",
            hospital="General", city="Toronto", units=1, urgency="normal", status="fulfilled")
        self.drive = DonationDrive.objects.create(
            title="Chapter Drive", date=datetime.date.today() + datetime.timedelta(days=1),
            start_time=datetime.time(9), end_time=datetime.time(15), place="Hall", slots=1)
        # an available O- donor in Windsor (gets the "blood needed" email)
        self.donor = User.objects.create_user("o_donor", email="donor@example.com", password="pw12345pw")
        prof, _ = DonorProfile.objects.get_or_create(user=self.donor)
        prof.blood_type, prof.city, prof.available = self.o_neg, "Windsor", True
        prof.save()

    # ---- lec4: custom manager / QuerySet, get_absolute_url, unique_together
    def test_queryset_manager_methods(self):
        self.assertIn(self.req, BloodRequest.objects.active())
        self.assertNotIn(self.done, BloodRequest.objects.active())
        self.assertEqual(list(BloodRequest.objects.active().critical()), [self.req])
        self.assertEqual(BloodRequest.objects.in_city(" windsor ").count(), 1)
        self.assertEqual(BloodRequest.objects.for_types(["A+"]).count(), 1)

    def test_get_absolute_url_and_redirect_obj(self):
        self.assertEqual(self.req.get_absolute_url(), reverse("request_detail", args=[self.req.pk]))
        self.client.login(username="owner", password="pw12345pw")
        r = self.client.post(reverse("post_request"), {
            "patient": "Redirect test", "blood_type": self.o_neg.id, "hospital": "H",
            "city": "Windsor", "units": 1, "urgency": "urgent", "status": "open", "notes": ""})
        new = BloodRequest.objects.get(patient="Redirect test")
        self.assertRedirects(r, new.get_absolute_url())

    def test_review_unique_together(self):
        from django.db import IntegrityError, transaction
        from .models import Review
        Review.objects.create(reviewer=self.other, user=self.owner, rating=5, comment="a")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(reviewer=self.other, user=self.owner, rating=4, comment="b")

    # ---- Week 6: mini-CMS (Article, abstract base model, second manager, generic views)
    def test_article_list_detail_and_category_filter(self):
        from .models import Article
        self.assertGreaterEqual(Article.published.count(), 4)        # seeded by migration 0008
        r = self.client.get(reverse("article_list"))
        self.assertContains(r, "Before you donate")
        r = self.client.get(reverse("article_list"), {"category": "news"})
        self.assertContains(r, "Holiday Critical-Stock Drive")
        self.assertNotContains(r, "Before you donate")
        art = Article.published.first()
        r = self.client.get(art.get_absolute_url())
        self.assertContains(r, art.title)

    def test_draft_article_hidden_but_slug_unique(self):
        from .models import Article
        a = Article.objects.create(title="Secret draft", summary="s", body="b", is_published=False)
        b = Article.objects.create(title="Secret draft", summary="s", body="b", is_published=False)
        self.assertNotEqual(a.slug, b.slug)
        self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("article_list")), "Secret draft")
        self.assertEqual(self.client.get(reverse("article_detail", args=["no-such-article"])).status_code, 404)

    def test_admin_article_publish_action(self):
        from .models import Article
        User.objects.create_superuser("boss", "boss@example.com", "pw12345pw")
        self.client.login(username="boss", password="pw12345pw")
        a = Article.objects.create(title="To publish", summary="s", body="b", is_published=False)
        self.client.post(reverse("admin:donors_article_changelist"),
                         {"action": "publish", "_selected_action": [a.pk]})
        a.refresh_from_db()
        self.assertTrue(a.is_published)
        self.assertEqual(self.client.get(reverse("admin:donors_article_add")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:donors_donorprofile_change",
                                                 args=[self.donor.donor_profile.pk])).status_code, 200)

    # ---- lec10a: Groups and permissions
    def test_drive_bookings_needs_view_permission(self):
        from django.contrib.auth.models import Group
        url = reverse("drive_bookings", args=[self.drive.pk])
        self.client.login(username="other", password="pw12345pw")
        self.assertEqual(self.client.get(url).status_code, 302)      # user_passes_test -> login
        self.other.groups.add(Group.objects.get(name="Drive organisers"))
        self.assertTrue(User.objects.get(pk=self.other.pk).has_perm("donors.view_donationdrive"))
        r = self.client.get(url)
        self.assertContains(r, "Chapter Drive")
        self.assertContains(r, "No bookings yet")

    # ---- lec10b: test cookie
    def test_login_test_cookie(self):
        self.client.get(reverse("login"))
        self.assertIn("testcookie", self.client.session)
        self.client.post(reverse("login"), {"username": "owner", "password": "pw12345pw"})
        self.assertNotIn("testcookie", self.client.session)
        self.assertIn("_auth_user_id", self.client.session)

    # ---- Week 9: atomic booking can't oversell the last seat
    def test_booking_last_seat_is_atomic(self):
        url = reverse("book_drive", args=[self.drive.pk])
        self.client.post(url, {"name": "First", "email": "first@example.com", "phone": ""})
        self.assertEqual(self.drive.bookings.count(), 1)
        r = self.client.post(url, {"name": "Second", "email": "second@example.com", "phone": ""}, follow=True)
        self.assertEqual(self.drive.bookings.count(), 1)
        self.assertContains(r, "fully booked")

    # ---- Week 7: Django REST Framework CRUD
    def test_drf_list_detail_hide_contact(self):
        data = self.client.get("/api/rest/requests/", HTTP_ACCEPT="application/json").json()
        self.assertEqual([d["patient"] for d in data], ["ChapterPatient"])   # active only
        item = data[0]
        self.assertEqual(item["blood_type"], "O-")
        self.assertNotIn("email", item)
        self.assertNotIn("phone", item)
        r = self.client.get(reverse("api:rest_request_detail", args=[self.req.pk]), HTTP_ACCEPT="application/json")
        self.assertEqual(r.json()["requester"], "owner")
        self.assertEqual(self.client.get(reverse("api:rest_request_detail", args=[99999]),
                                         HTTP_ACCEPT="application/json").status_code, 404)

    def test_drf_create_needs_login_and_validates(self):
        url = reverse("api:rest_requests")
        body = {"patient": "Api patient", "blood_type": "A+", "hospital": "H", "city": "windsor", "units": 2}
        self.assertEqual(self.client.post(url, body, content_type="application/json").status_code, 403)
        self.client.login(username="other", password="pw12345pw")
        r = self.client.post(url, body, content_type="application/json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["requester"], "other")
        self.assertEqual(r.json()["city"], "Windsor")
        r = self.client.post(url, dict(body, units=50, blood_type="ZZ"), content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("units", r.json())
        self.assertIn("blood_type", r.json())

    def test_drf_update_delete_owner_only(self):
        url = reverse("api:rest_request_detail", args=[self.req.pk])
        self.client.login(username="other", password="pw12345pw")
        self.assertEqual(self.client.patch(url, {"status": "matched"}, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.login(username="owner", password="pw12345pw")
        r = self.client.patch(url, {"status": "matched"}, content_type="application/json")
        self.assertEqual(r.json()["status"], "matched")
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(BloodRequest.objects.filter(pk=self.req.pk).exists())

    # ---- Week 7: GraphQL
    def _gql(self, query):
        import json
        return self.client.post("/graphql/", json.dumps({"query": query}),
                                content_type="application/json").json()

    def test_graphql_query(self):
        data = self._gql('{ allRequests(bloodType: "o-") { patient city bloodType { name canReceiveFrom } }'
                         ' allDrives { title bookedCount } bloodTypes { name } }')["data"]
        self.assertEqual(data["allRequests"][0]["patient"], "ChapterPatient")
        self.assertEqual(data["allRequests"][0]["bloodType"]["canReceiveFrom"], ["O-"])
        self.assertEqual(data["allDrives"][0]["bookedCount"], 0)
        self.assertEqual(len(data["bloodTypes"]), 2)
        data = self._gql('{ requestById(id: %d) { patient } }' % self.req.pk)["data"]
        self.assertEqual(data["requestById"]["patient"], "ChapterPatient")
        # private fields are not in the schema at all
        self.assertIn("errors", self._gql("{ allRequests { requester { email } } }"))

    def test_graphql_mutations(self):
        from .models import ContactMessage
        ok = self._gql('mutation { createContactMessage(name: "Ana", email: "ana@example.com", '
                       'subject: "Hi", message: "Great app") { ok errors } }')
        self.assertTrue(ok["data"]["createContactMessage"]["ok"])
        self.assertTrue(ContactMessage.objects.filter(email="ana@example.com").exists())
        bad = self._gql('mutation { createContactMessage(name: "A", email: "nope", '
                        'subject: "Hi", message: "x") { ok errors } }')
        self.assertFalse(bad["data"]["createContactMessage"]["ok"])
        q = 'mutation { updateRequestStatus(id: %d, status: "matched") { ok request { status } } }' % self.req.pk
        self.assertIn("errors", self._gql(q))                          # guest
        self.client.login(username="other", password="pw12345pw")
        self.assertIn("errors", self._gql(q))                          # not the owner
        self.client.login(username="owner", password="pw12345pw")
        self.assertEqual(self._gql(q)["data"]["updateRequestStatus"]["request"]["status"], "matched")

    # ---- Week 6: parameterised raw SQL is safe from SQL injection
    def test_raw_sql_is_parameterised(self):
        from .views.v_charan import open_requests_by_city
        self.assertEqual(open_requests_by_city("O-"), [("Windsor", 1, 2)])
        self.assertEqual(open_requests_by_city("O-' OR '1'='1"), [])
        r = self.client.get(reverse("insights"), {"type": "O-"})
        self.assertContains(r, "Where is O- needed?")
        r = self.client.get(reverse("insights"), {"type": "x' OR 1=1--"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Pick a blood type")

    # ---- Week 8/9: Celery tasks (eager), ThreadPoolExecutor, management command
    def test_new_request_emails_matching_donors(self):
        from django.core import mail
        self.client.login(username="owner", password="pw12345pw")
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("post_request"), {
                "patient": "Celery patient", "blood_type": self.o_neg.id, "hospital": "H",
                "city": "Windsor", "units": 1, "urgency": "critical", "status": "open", "notes": ""})
        self.assertEqual([m.to for m in mail.outbox], [["donor@example.com"]])
        self.assertIn("O- blood needed in Windsor", mail.outbox[0].subject)

    def test_notify_skips_normal_and_incompatible(self):
        from .tasks import notify_matching_donors
        self.assertEqual(notify_matching_donors(self.done.pk), 0)        # fulfilled
        a_req = BloodRequest.objects.create(requester=self.owner, blood_type=self.a_pos, patient="P",
                                            hospital="H", city="Windsor", units=1, urgency="critical")
        self.assertEqual(notify_matching_donors(a_req.pk), 1)           # O- can give to A+
        o_pos = BloodType.objects.create(name="AB+", slug="ab-pos")
        self.donor.donor_profile.blood_type = o_pos
        self.donor.donor_profile.save()
        self.assertEqual(notify_matching_donors(self.req.pk), 0)        # AB+ can't give to O-
        self.assertEqual(notify_matching_donors(99999), 0)

    def test_drive_reminder_command(self):
        from io import StringIO
        from django.core import mail
        from django.core.management import call_command
        self.drive.bookings.create(name="Booked", email="booked@example.com")
        out = StringIO()
        call_command("send_drive_reminders", stdout=out)
        self.assertIn("Sent 1 drive reminder", out.getvalue())
        self.assertEqual(mail.outbox[0].to, ["booked@example.com"])

    def test_celery_app_is_configured(self):
        from lifedrop import celery_app
        from .tasks import send_email_task
        self.assertTrue(celery_app.conf.task_always_eager)
        self.assertIn("donors.tasks.send_email_task", celery_app.tasks)
        send_email_task.delay("x@example.com", "S", "B")
        from django.core import mail
        self.assertEqual(mail.outbox[-1].to, ["x@example.com"])
