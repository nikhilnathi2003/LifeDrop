# LifeDrop

A Django web app that connects **blood donors** with people who urgently need their
type, nearby. COMP 8347 – Internet Applications / Distributed Systems · Group 6 ·
University of Windsor · Fall 2026.

## Team & file ownership

Every member owns their own module files, so we can work without clashing.

| Member | Focus | Models file | Views file | Forms file |
|---|---|---|---|---|
| Sujith Chitram | Requests & fixtures | `donors/models/m_sujith.py` | `donors/views/v_sujith.py` | `donors/forms/f_sujith.py` |
| Venkata Charan Sai Doniparthi | Search & image uploads | `donors/models/m_charan.py` | `donors/views/v_charan.py` | `donors/forms/f_charan.py` |
| Sneha Gunturu | Design, pages, drives | `donors/models/m_sneha.py` | `donors/views/v_sneha.py` | `donors/forms/f_sneha.py` |
| Nikhil Goud Nathi | Accounts & auth | `donors/models/m_nikhil.py` | `donors/views/v_nikhil.py` | `donors/forms/f_nikhil.py` |
| Sai Srinivas Uppara | Messaging & user history | `donors/models/m_sai.py` | `donors/views/v_sai.py` | `donors/forms/f_sai.py` |

Templates are split the same way (Sneha owns `base.html` + the static pages,
Nikhil owns the `registration/` auth pages, etc.).

## Run it

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata initial_data
python manage.py runserver
```

Open http://127.0.0.1:8000/

**Demo accounts** (password `donor1234`): `rahul`, `sara`, `wei`, `amara`.
Admin: `admin` / `admin12345` at `/admin/` (in the included `db.sqlite3`). On a fresh
database, create one with `python manage.py createsuperuser`.

`migrate` also seeds four upcoming donation drives (migration `0004_seed_drives`).

### Run it with Docker (Week 10)

```bash
docker compose up --build        # or: docker build -t lifedrop . && docker run -p 8000:8000 lifedrop
```

`docker compose` starts four containers: **web** (gunicorn, http://localhost:8000),
**rabbitmq** (message broker, UI on http://localhost:15672), a Celery **worker** that sends
the notification emails, and Celery **beat** for the daily drive reminders. The web
container runs `migrate` + `loaddata initial_data` first; WhiteNoise serves the static files.

Settings come from the environment (`DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`,
`DJANGO_SECRET_KEY`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `CELERY_BROKER_URL`, ...). Copy
`.env.example` to `.env` to set them; `.env` is git-ignored. GitHub Actions
(`.github/workflows/tests.yml`) runs the checks and tests on every push.

Production servers without Docker (Week 8: WSGI vs ASGI):

```bash
python manage.py collectstatic --noinput
gunicorn lifedrop.wsgi:application --workers 3          # WSGI
uvicorn lifedrop.asgi:application --port 8000           # ASGI (async views run natively)
celery -A lifedrop worker -l info                       # needs CELERY_BROKER_URL + CELERY_TASK_ALWAYS_EAGER=0
```

Without a broker (the default), Celery tasks run straight away inside the web process,
so `runserver` alone is enough for the demo. `python manage.py send_drive_reminders`
sends tomorrow's drive reminders by hand.

### JSON API (Week 7)

Read-only endpoints under the `api` URL namespace (`donors/api_urls.py`):

| URL | What it returns |
|---|---|
| `/api/` | list of endpoints |
| `/api/requests/?blood_type=O-&city=Windsor&status=open&limit=20` | blood requests (no phone/email) |
| `/api/requests/<id>/` | one request + compatible donor types (JSON 404 if missing) |
| `/api/drives/` | upcoming drives with seats left and blood types needed |
| `/api/stats/` | live numbers — an **async** view using `asyncio.gather` (Week 8) |

**Django REST Framework (Week 7, `donors/serializers.py`)** — full CRUD with `@api_view`,
a `ModelSerializer` and `permission_classes`. Open it in a browser for DRF's browsable API.

| Method + URL | Who |
|---|---|
| `GET /api/rest/requests/?blood_type=O-&city=Windsor` · `GET /api/rest/requests/<id>/` | anyone |
| `POST /api/rest/requests/` | logged-in users (session or HTTP Basic) |
| `PUT` / `PATCH` / `DELETE /api/rest/requests/<id>/` | the request's owner only |

```bash
curl -u sara:donor1234 -X PATCH -H "Content-Type: application/json" \
     -d '{"status": "matched"}' http://127.0.0.1:8000/api/rest/requests/1/
```

**GraphQL (Week 7, `donors/schema.py`)** — open http://127.0.0.1:8000/graphql/ for GraphiQL.
Queries `allRequests(bloodType, city, status, limit)`, `requestById(id)`, `allDrives`,
`bloodTypes`; mutations `createContactMessage(...)` and `updateRequestStatus(id, status)`
(owner only).

## Tests

```bash
python manage.py test donors
```

## Status — complete

All parts are built and working, split evenly across the five members. See
`TEAM_FILES.md` for exactly which files each person owns.

### Features by member

**Sujith Chitram — Requests**
- Home `ListView` with keyword / blood-type / city **search** + **urgency filter chips**
- **Live stats** band (open, critical, donors available, lives helped — real DB numbers)
- Custom QuerySet manager: `BloodRequest.objects.active().critical()`, `get_absolute_url()`
- **REST API with Django REST Framework** (`donors/serializers.py`, `/api/rest/requests/`)
- Request `DetailView`, **post / edit** a request
- **Status management**: mark a request **fulfilled** / **reopen** it, **delete** (with confirmation)
- **Blood compatibility** (`BloodType.donor_type_names()`): each request lists compatible donor
  types, and the owner sees **"Donors who can help"** — available, compatible donors, same city first
- **Share request** button (native share on phones, copy-link on desktop)

**Venkata Charan Sai Doniparthi — Search & uploads**
- Requisition **photo upload** + **delete photo**
- **Saved / bookmarked** requests (session based, works for guests)
- **Recent searches** page + **advanced search** built on `AdvancedSearchForm`: tick several blood
  types / urgencies (checkboxes), city, minimum units, sort (radio buttons), plus popular blood types
- **Insights** page that refreshes its numbers from `/api/stats/` with `fetch()` (async view),
  plus "Where is O- needed?" built with one **parameterised raw SQL** query (SQL-injection safe)
- **GraphQL API** (`donors/schema.py`, `/graphql/`)

**Sneha Gunturu — Pages, reviews & content**
- About / Contact / Team, the Bootstrap **design system** (`base.html`, `site.css`)
- **Leave-a-review** flow (1–5 star radio buttons, "You must enter a rating between 1 and 5!")
- **FAQ**, **eligibility self-check** (interactive) & blood-compatibility table
- **Donation drives** stored in the DB (`DonationDrive`) with **seat booking** (`DriveBooking`) for
  guests and members — seats-left bar, full drives blocked, one booking per email
- Drives have a **many-to-many** `blood_types_needed`; staff add drives at `/drives/new/`
  (`permission_required` via the **"Drive organisers" group**, checkboxes, `save(commit=False)` +
  `save_m2m()`); organisers see each drive's **bookings list**; `/api/drives/` JSON; booking runs
  in `transaction.atomic()` so the last seat can't be taken twice
- **Learn: tips & news** (`/learn/`): a small **CMS** — `Article` model (abstract `TimeStampedModel`
  base, `published` manager, auto slug), written and published from the admin, shown with
  `ListView` (category filter, pagination) and `DetailView` (drafts give 404)
- Custom **404 / 500** pages

**Nikhil Goud Nathi — Accounts & donors**
- **Register / login / logout**, password reset
- Login keeps the **previous login time in the session** and sets the session length with
  `set_expiry()` ("Keep me logged in" = 2 weeks, otherwise 1 hour); shown on the dashboard
- Login checks the browser accepts cookies (`set_test_cookie` / `test_cookie_worked`);
  session settings (`SESSION_COOKIE_AGE`, `SESSION_EXPIRE_AT_BROWSER_CLOSE`) and HTTPS-only
  cookies + HSTS when `DEBUG` is off
- **Donor profile** + donor-card upload → Verified-donor badge, **eligibility** (56-day rule)
- **Change password** while signed in; login returns you to the page you came from
- **Donor directory** (searchable, public), **public donor profiles** (with a Message button)
- **Donor dashboard**: points/levels, **requests your blood type can help with**, your drive bookings

**Sai Srinivas Uppara — Messaging, guest donation & history**
- Message the requester / one-click **offer to donate**
- **Guest donation — no sign-in required** (the GA-requested feature): anyone can offer with just a name + phone
- **Inbox** (with "New" badges), **conversation threads with reply**, **user-history** page
- **Report a request** (spam / fake / duplicate, picked with radio buttons) — saved as a `Report`
- Offer notification emails are sent on a **background thread** so pages never wait for email
- **Celery** tasks (`donors/tasks.py`): a new urgent/critical request emails every compatible,
  available donor in that city (sent in parallel with a `ThreadPoolExecutor`); daily
  **drive reminders** (Celery beat, or `python manage.py send_drive_reminders`)

### Tech
- **15 models** (incl. a many-to-many and an abstract base model), 8 migrations (incl. 3 data
  migrations), admin with `fieldsets`, grouped `fields`, Stacked/Tabular inlines, `list_editable`,
  `prepopulated_fields`, model-method columns, `filter_horizontal` and custom actions; JSON fixture
- **95 automated tests** (`python manage.py test donors`)
- JSON API with its own URL namespace, **Django REST Framework** CRUD, **GraphQL**, an async view
- Groups + permissions (`permission_required`, `has_perm`, `{% if perms... %}`)
- **Celery** + RabbitMQ, `ThreadPoolExecutor`, `transaction.atomic`
- Dockerfile (gunicorn) + docker-compose (web, RabbitMQ, worker, beat) + WhiteNoise + GitHub Actions CI
- See **`COURSE_COVERAGE.md`** for where every lab / lecture topic is used
- Sessions + cookies, `ListView` / `DetailView`, Bootstrap 5 theme, custom SVG art
- Every page renders and every view is reachable (system check clean)
