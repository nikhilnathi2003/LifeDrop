# LifeDrop — who owns which files

Every member has their own model / view / form file plus the templates for their
features, so each person can commit their own part without clashing. Shared files
(urls, admin, base template, CSS) are listed at the bottom.

---

## Sujith Chitram — Requests, search list, status
- `donors/models/m_sujith.py` — `BloodType`, `BloodRequest`
- `donors/views/v_sujith.py` — `RequestListView` (home + search + urgency filter + live stats),
  `RequestDetailView`, `post_request`, `edit_request`, `my_requests`, `mark_fulfilled`, `reopen_request`,
  `delete_request`, JSON API: `api_index`, `api_requests`, `api_request_detail`, Django REST Framework
  CRUD: `rest_request_list`, `rest_request_detail`
- `donors/serializers.py` — `BloodRequestSerializer`, `BloodTypeSerializer` (DRF)
- `donors/forms/f_sujith.py` — `RequestForm`, `EditRequestForm` (Meta `labels` / `help_texts`)
- Templates: `templates/donors/home.html`, `request_detail.html`, `request_form.html`, `my_requests.html`,
  `request_confirm_delete.html`

## Venkata Charan Sai Doniparthi — Search, uploads & insights
- `donors/models/m_charan.py` — `RequestImage`, `SearchQuery`
- `donors/views/v_charan.py` — `upload_images`, `delete_image`, `toggle_save`,
  `saved_requests`, `recent_searches`, `advanced_search`, `insights`, `request_gallery`,
  `browse_cities`, `api_stats` (async JSON view), `open_requests_by_city` (parameterised raw SQL)
- `donors/schema.py` — GraphQL schema (graphene-django): queries + mutations at `/graphql/`
- `donors/forms/f_charan.py` — `ImageForm`, `SearchForm`, `AdvancedSearchForm`
- Templates: `templates/donors/upload_images.html`, `saved_requests.html`,
  `recent_searches.html`, `advanced_search.html`, `insights.html`, `gallery.html`,
  `browse_cities.html`

## Sneha Gunturu — Pages, reviews, design
- `donors/models/m_sneha.py` — `ContactMessage`, `Review`, `DonationDrive`, `DriveBooking`,
  `TimeStampedModel` (abstract), `Article` (+ `PublishedArticleManager`)
- `donors/views/v_sneha.py` — `contact`, `about`, `team`, `leave_review`, `faq`, `eligibility`, `drives`,
  `book_drive` (atomic), `add_drive` (`permission_required`), `drive_bookings` (organisers),
  `api_drives`, `ArticleListView`, `ArticleDetailView`
- `donors/forms/f_sneha.py` — `ContactForm`, `ReviewForm`, `DriveBookingForm`, `DriveForm`
- Templates: `templates/donors/about.html`, `contact.html`,
  `team.html`, `leave_review.html`, `faq.html`, `eligibility.html`, `drives.html`, `book_drive.html`,
  `drive_form.html`, `drive_bookings.html`, `article_list.html`, `article_detail.html`,
  `templates/403.html`, `templates/404.html`, `templates/500.html`
- (The `base.html`, `site.css`, `hero.svg` and `_home_marketing.html` design foundation is
  **shared** — it is used by every member's pages, so it is listed under Shared below, not
  counted toward one person.)

## Nikhil Goud Nathi — Accounts & donors
- `donors/models/m_nikhil.py` — `DonorProfile`, `DonorVerification`
- `donors/views/v_nikhil.py` — `register`, `profile`, `upload_card`,
  `donor_directory`, `donor_public`, `donor_dashboard`, `leaderboard`, `account_settings`,
  `LifeDropLoginView` (session `last_login` + `set_expiry` + test cookie)
- `donors/forms/f_nikhil.py` — `RegisterForm`, `DonorProfileForm`, `DonorVerificationForm`
- Templates: `templates/donors/register.html`, `profile.html`, `donor_directory.html`,
  `donor_public.html`, `dashboard.html`, `leaderboard.html`, `account.html`,
  `templates/registration/*.html`

## Sai Srinivas Uppara — Messaging, guest donation, history
- `donors/models/m_sai.py` — `Message`, `UserVisit`, `GuestOffer`, `Report`
- `donors/views/v_sai.py` — `send_message`, `offer_to_donate`, **`guest_donate`** (no login — GA feature),
  `inbox`, `thread`, `user_history`, `report_request`
- `donors/tasks.py` — Celery tasks: `send_email_task`, `notify_matching_donors` (ThreadPoolExecutor),
  `send_drive_reminders`
- `donors/management/commands/send_drive_reminders.py` (+ the two empty `__init__.py` files)
- `donors/forms/f_sai.py` — `MessageForm`, `ReportForm`, `GuestOfferForm`
- Templates: `templates/donors/guest_donate.html`, `inbox.html`, `thread.html`, `history.html`,
  `report_request.html`

---

## Shared (whoever merges)
- **Design foundation (used by all):** `templates/base.html`, `templates/donors/_home_marketing.html`,
  `static/css/site.css`, `static/img/hero.svg`
- `donors/urls.py` — all paths; `donors/api_urls.py` — the `api` namespace
- `donors/admin.py` — admin registrations
- `donors/context_processors.py` — navbar search / counts
- `donors/views/_helpers.py` (incl. `SafePaginationMixin`), `donors/forms/_base.py`, `donors/tests.py`
- `donors/migrations/` — `0001_initial.py`, `0002_guestoffer.py`, `0003_drives_reports.py`,
  `0004_seed_drives.py`, `0005_lab_features.py`, `0006_seed_drive_types.py`,
  `0007_articles_cms_and_meta.py`, `0008_seed_articles_and_groups.py`
- `donors/fixtures/initial_data.json` — demo data
- `lifedrop/urls.py` (auth routes, `/api/` include, `/graphql/`), `lifedrop/settings.py`,
  `lifedrop/celery.py`, `lifedrop/__init__.py` (loads Celery)
- Deployment: `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.env.example`, `.gitignore`,
  `requirements.txt`, `.github/workflows/tests.yml`
- `COURSE_COVERAGE.md` — where each lab / lecture topic is used
