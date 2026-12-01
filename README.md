# 🇱🇧 Rihla: from the first click to the last dinner

**Rihla** (رحلة, "journey") is an online travel agency for **Lebanese travelers**. It only sells trips to countries
that a Lebanese passport can enter **without arranging a visa in advance**. Pick a country and everything is
in one place: entry rules, monuments, food, hotels, flights from Beirut, approved local guides and the real
cost of the trip. Then book the whole trip in a few clicks.

> GIN446 Web final project, Group 5: **Joe Atallah** and **Gebran Gebran**. Flights, hotels and payments are **simulated**: no real money is charged.

![Homepage](docs/screenshots/home.png)

---

## Contents
- [Features](#features)
- [Technologies](#technologies)
- [Database design](#database-design)
- [Project structure](#project-structure)
- [Setup and run locally](#setup-and-run-locally)
- [Test logins](#test-logins)
- [Automated tests](#automated-tests)
- [Deploy on Render](#deploy-on-render)
- [Code guide and exam questions](#code-guide-and-exam-questions)
- [Security](#security)
- [Screenshots](#screenshots)
- [Credits and sources](#credits-and-sources)

---

## Features

### Destinations (visa-free for a Lebanese passport)
| Country | Entry | Max stay | Direct flight from Beirut |
|---|---|---|---|
| 🇹🇷 Turkey | Visa-free | 90 days in any 180 | Yes |
| 🇦🇲 Armenia | Visa on arrival | 120 days per year | Yes |
| 🇪🇬 Egypt | Visa-free under conditions (charter to Sharm / Hurghada, groups, under 16 / over 50) | 90 days in any 180 | Yes |
| 🇯🇴 Jordan | Visa-free | 3 months in any 6 | Yes |
| 🇬🇪 Georgia | Visa-free (health insurance required) | 1 year | Summer only |
| 🇲🇾 Malaysia | Visa-free | 90 days in any 180 | No (via Doha / Dubai / Istanbul) |

Each country page shows a **"With a Lebanese passport"** card (entry type, maximum stay, direct flight,
popularity with Lebanese travelers, conditions), real photos, monuments with entry prices, restaurants with a
must-try dish, stays, flights with seats left, approved guides with ratings, and a **live trip-cost calculator**.
It also shows **live data**: the weather now and for 7 days (Open-Meteo), the exchange rate to the local currency and
to Lebanese pounds with a converter (ExchangeRate-API), and real descriptions from **Wikipedia**. A **map**
(OpenStreetMap + Leaflet) shows every monument, restaurant and stay at its real position, with addresses and opening
hours, and can find more restaurants nearby, live.
The research behind the list is in [docs/VISA_RESEARCH.md](docs/VISA_RESEARCH.md). Visa rules change: the site
reminds travelers to confirm with official sources.

### Three roles
**Traveler**
- Sign up, log in, log out.
- Search destinations by month, days, budget, interest, and "no visa needed in advance".
- **Ideas for you**: 3 smart suggestions on the homepage (warm weather, cheapest flights, countries not visited yet), each with its reasons.
- Press **Plan this trip**: pick a flight, then a stay, then a guide (and how many days) in **3 simple steps** (each can be skipped), with **smart tips** on the side, review the total and pay on a **simulated checkout**.
- At checkout, enter **each traveler's name and passport** (one per seat). The passport must be valid 6 months after the return; country rules (Georgia's insurance, Egypt's conditions) are tick boxes.
- **Booking confirmation** with a booking reference (e.g. `RH-7K2Q9M`), day-by-day itinerary, travelers (passport masked), "Before you go" checklist and the weather for the trip; print / save as PDF, add to calendar (`.ics`).
- **Messages**: write to a guide before booking or before the trip; new replies appear without reloading.
- **My Trips**: upcoming, past and cancelled trips; cancel an upcoming trip (flight seats are released).
- **Rate a guide** (1-5 stars + comment), only after a finished trip with that guide.

**Guide**
- Sign up as a guide (country, languages, bio, daily price). The profile stays **pending** until an admin approves it.
- Dashboard: approval status, bookings, **earnings after commission**, average rating and reviews.
- **Messages** from travelers, with an unread counter in the menu.
- Edit the profile (a rejected guide who edits is sent back for approval).

**Admin**
- Dashboard: total sales, **commission earned**, money owed to providers, bookings by product and destination.
- Approve / reject guides.
- Full create / edit / delete for countries, monuments, restaurants, stays and flights.
- All bookings with a status filter, and the **commission rate** setting.

### Business rules
- The platform keeps a **commission** (10% by default, set by the admin) on every flight, stay and guide booked.
  Each booking stores the total, the commission and the amount owed to the provider, plus the rate used at
  booking time (changing the rate never rewrites old bookings).
- Booking a flight **reduces the seats**; cancelling **restores** them. Seats are taken with one conditional SQL
  `UPDATE`, so a flight can never be overbooked.
- A guide's **star rating** is the average of reviews from travelers who **actually booked** that guide
  (one review per booking).
- A trip must start in the future, stay in one country, match the flight dates, and not book more nights or
  guide days than it lasts. These rules live in one function, `services/booking.py → create_booking()`, used by
  the checkout page and the sample data.

---

## Technologies

| Technology | Role |
|---|---|
| **HTML5, CSS3, JavaScript** | Pages, styling (Lebanese flag palette), live trip-cost calculator (`fetch()`) |
| **Bootstrap 5** | Responsive grid and components (phone and desktop) |
| **Python 3.12 + Flask 3** | Back end: routes split into Blueprints (public, auth, traveler, guide, admin) |
| **Jinja2** | HTML templates with one shared layout |
| **SQLite + Flask-SQLAlchemy** | Database and models (one file: `instance/rihla.db`) |
| **Werkzeug security** | Password hashing (`generate_password_hash` / `check_password_hash`, scrypt) |
| **python-dotenv** | Loads secrets from `.env` |
| **Gunicorn** | Production web server on Render |
| **Fonts** | Fraunces (titles) and Inter (text), from Google Fonts |
| **Git + GitHub, VS Code** | Version control and editor |

---

## Database design

14 tables. Money is stored as **whole cents** (integers), so $12.50 is `1250` and there are no rounding errors.

```mermaid
erDiagram
    USERS ||--o| GUIDE_PROFILES : "is a guide"
    USERS ||--o{ BOOKINGS : makes
    USERS ||--o{ REVIEWS : writes
    COUNTRIES ||--o{ MONUMENTS : has
    COUNTRIES ||--o{ RESTAURANTS : has
    COUNTRIES ||--o{ STAYS : has
    COUNTRIES ||--o{ FLIGHTS : "flown to"
    COUNTRIES ||--o{ GUIDE_PROFILES : "guides in"
    BOOKINGS ||--|{ BOOKING_ITEMS : contains
    FLIGHTS ||--o{ BOOKING_ITEMS : "booked as"
    STAYS ||--o{ BOOKING_ITEMS : "booked as"
    GUIDE_PROFILES ||--o{ BOOKING_ITEMS : "booked as"
    BOOKING_ITEMS ||--o| REVIEWS : "reviewed once"
    GUIDE_PROFILES ||--o{ REVIEWS : receives

    USERS {
        int id PK
        string email UK
        string password_hash
        string role
    }
    COUNTRIES {
        int id PK
        string slug UK
        string entry_type
        string max_stay
        int popularity
    }
    FLIGHTS {
        int id PK
        int country_id FK
        date depart_date
        int price_cents
        int seats_available
    }
    STAYS {
        int id PK
        int country_id FK
        int price_per_night_cents
    }
    GUIDE_PROFILES {
        int id PK
        int user_id FK
        int country_id FK
        int price_per_day_cents
        string status
    }
    BOOKINGS {
        int id PK
        int traveler_id FK
        int total_cents
        float commission_rate
        int commission_cents
        int provider_cents
        string status
    }
    BOOKING_ITEMS {
        int id PK
        int booking_id FK
        string item_type
        int quantity
        int line_total_cents
    }
    REVIEWS {
        int id PK
        int booking_item_id FK
        int rating
    }
```

Also: `settings` (the commission rate), `booking_travelers` (the people on a trip: name, birth date, passport),
`conversations` and `messages` (chats between travelers and guides).
The full SQL is in [database/schema.sql](database/schema.sql) (generated from `models.py`).

---

## Project structure

```
rihla/
├─ app.py               application factory, error pages, CLI commands (init-db, db-summary)
├─ config.py            settings read from .env
├─ extensions.py        SQLAlchemy object + SQLite foreign keys ON
├─ models.py            the 14 tables as Python classes
├─ seed.py / photos.py  sample data (6 countries, users, bookings) and real photo credits
├─ places.py            real coordinates, addresses, opening hours (OpenStreetMap) and Wikipedia titles
├─ security.py          login sessions, @role_required, CSRF tokens
├─ validators.py        server-side form validation
├─ services/            business logic (the rules), used by the routes
│  ├─ booking.py        create_booking / cancel_booking (the ONLY booking code)
│  ├─ pricing.py        commission split, trip estimate, money formatting
│  ├─ search.py         countries, flights, stays, guides with ratings
│  ├─ basket.py         trip basket stored in the session
│  ├─ reviews.py        who may review a guide
│  └─ suggestions.py    "Ideas for you" and "Smart tips" (simple, explainable rules)
├─ blueprints/          routes: public, auth, traveler, guide, admin (+ admin_resources), messages
├─ templates/           Jinja pages (layout.html + one folder per role)
├─ static/              css/style.css, js/main.js, js/calculator.js, js/live.js (weather, rates, Wikipedia),
│                       js/map.js (map), js/chat.js (messages)
├─ database/schema.sql  exported SQL schema
├─ tests/               automated tests (Python's built-in unittest)
└─ docs/                CODE_GUIDE.md (every file explained + exam questions), PLAN.md, VISA_RESEARCH.md, screenshots/
```

---

## Setup and run locally

Requirements: **Python 3.12** (on Windows, the `py` launcher) and Git.

```powershell
git clone https://github.com/web446/rihla.git
```
```powershell
cd rihla
```
```powershell
py -m venv .venv
```
```powershell
.venv\Scripts\activate
```
```powershell
pip install -r requirements.txt
```
```powershell
Copy-Item .env.example .env
```
Optionally put a random `SECRET_KEY` in `.env`
(`py -c "import secrets; print(secrets.token_hex(32))"`), then create the database with sample data and run:
```powershell
flask --app app init-db
```
```powershell
flask --app app run --debug
```
Open **http://127.0.0.1:5000**. `flask --app app init-db` can be run again at any time to reset all data.

macOS / Linux: use `python3 -m venv .venv`, `source .venv/bin/activate` and `cp .env.example .env`.

---

## Test logins

Local, fake accounts created by `init-db`:

| Role | Email | Password | What to try |
|---|---|---|---|
| Traveler | `traveler@rihla.test` | `Traveler123!` | Book a trip, cancel it, rate the guide of the past Cappadocia trip |
| Guide | `guide@rihla.test` | `Guide123!` | Aram Petrosyan (Armenia): earnings, reviews, edit profile |
| Admin | `admin@rihla.test` | `Admin123!` | Approve the pending guides (Nino, Daniel), edit content, change the commission |

---

## Automated tests

95 tests check the main rules of the site. They use Python's built-in **unittest**, so nothing extra
has to be installed. From the `rihla` folder:

```powershell
.venv\Scripts\python -m unittest -v
```

Each test starts from a fresh copy of the sample data in a **temporary database**, so the tests can run
in any order and never change `instance/rihla.db`.

| File | What it checks |
|---|---|
| `tests/test_booking_rules.py` | Password hashing, commission maths, no overbooking, cancelling gives seats back, invalid trips refused |
| `tests/test_auth.py` | Login, sign-up, guide sign-up (pending), roles (403), CSRF, logout is a POST, no open redirect |
| `tests/test_public_pages.py` | Every country page opens, trip-cost estimate, search filters, pending guides hidden, no AI chat |
| `tests/test_basket_checkout.py` | Basket total, simulated checkout, booking amounts, My Trips, cancel, privacy between travelers |
| `tests/test_reviews_and_guides.py` | Rating a guide once (past trips only), guide earnings, admin approves / rejects guides |
| `tests/test_admin.py` | Admin pages, adding and editing content, seat rules, delete rules, commission setting |
| `tests/test_plan_wizard.py` | The "Plan your trip" steps: login needed, skip, wrong items refused, guide days, full booking |
| `tests/test_new_features.py` | Travelers' details and passport rules, booking confirmation and calendar, messages (privacy, escaping), smart suggestions, map data |

The sample data uses fixed dates (flights from December 2026 to 2027), so the tests are meant to run before those flights leave.

---

## Deploy on Render

The site runs on [Render](https://render.com) as a free **Web Service**, the same way as the course labs.

| Setting | Value |
|---|---|
| Runtime | Python 3 |
| Build command | `pip install -r requirements.txt && flask --app app init-db` |
| Start command | `gunicorn app:app` |
| Environment variable | `SECRET_KEY` = a long random string (Render's **Generate** button) |
| Environment variable | `PYTHON_VERSION` = `3.12.8` |

The build command also creates the SQLite database with the sample data. On Render's free plan the disk is
not permanent: when the service restarts or is redeployed, the database goes back to the sample data. A free
service also sleeps after about 15 minutes without visits, so the first page can take up to a minute to load.

---

## Code guide and exam questions

[docs/CODE_GUIDE.md](docs/CODE_GUIDE.md) explains **every file** (front end, back end, database), and answers the
questions we expect at the presentation ("where is the sign-up code?", "how are passwords stored?", "which fonts?"...),
with the file and function to open for each answer.

---

## Security

- Passwords are **hashed** with scrypt (Werkzeug), never stored in plain text.
- **Sessions** are signed cookies; only the user id is stored, and the user is reloaded on every request.
- Every protected page uses **`@role_required(...)`**: wrong role → 403, not logged in → login page.
- **CSRF tokens** on every form; logout is a POST.
- **SQL injection** is prevented by SQLAlchemy's bound parameters (no SQL built from strings).
- **XSS** is prevented by Jinja's automatic escaping and `textContent` in JavaScript.
- **Validation** on the server for every form (the browser checks are only a convenience).
- Secrets live only in `.env`, which is never committed (`.env.example` shows the variables).

---

## Screenshots

> Taken from the running site with the sample data (`flask --app app init-db`).

| Page | Screenshot |
|---|---|
| Homepage | ![Homepage](docs/screenshots/home.png) |
| Country page + Lebanese passport card | ![Country page](docs/screenshots/country.png) |
| Trip basket and simulated checkout | ![Checkout](docs/screenshots/checkout.png) |
| My Trips | ![My Trips](docs/screenshots/trips.png) |
| Guide dashboard | ![Guide dashboard](docs/screenshots/guide.png) |
| Admin dashboard | ![Admin dashboard](docs/screenshots/admin.png) |
| Phone view | ![Phone](docs/screenshots/mobile.png) |

---

## Credits and sources

- **Photos:** 35 real photographs from [Wikimedia Commons](https://commons.wikimedia.org), under Creative Commons
  or public-domain licences. Every author and licence is listed on the site's **Photo credits** page (`/credits`)
  and in [photos.py](photos.py). No image is AI-generated.
- **Visa and travel research:** sources listed in [docs/VISA_RESEARCH.md](docs/VISA_RESEARCH.md)
  (Wikipedia, Beirut airport statistics, Turkish embassy, flight trackers). Rules change: always check official sources.
- **Fonts:** [Fraunces](https://fonts.google.com/specimen/Fraunces) and [Inter](https://fonts.google.com/specimen/Inter) (Google Fonts, SIL Open Font License).
- **Bootstrap 5** (MIT License), **Leaflet** (BSD-2).
- **Live data:** map tiles, place positions, addresses and opening hours © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL);
  [Weather data by Open-Meteo.com](https://open-meteo.com) (CC BY 4.0); [Rates By Exchange Rate API](https://www.exchangerate-api.com);
  descriptions from [Wikipedia](https://en.wikipedia.org) (CC BY-SA 4.0). All are listed on the site's credits page.
- Hotels, restaurants and monuments are real places; prices, flights, guides and travelers are **simulated** for this project.
- Development was assisted by Claude (Anthropic), an AI assistant, as declared in the project report.
