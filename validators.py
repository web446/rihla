"""Server-side form validation (same idea as the Chapter 9 lab).

Each validate_*() function takes request.form and returns a tuple:
    errors  : {field name: message}  (empty dict = everything is valid)
    cleaned : the trimmed / converted values, ready to save

The browser also checks the forms (required, minlength, type="email"...),
but those checks can be skipped, so the SERVER always checks again.
"""
import re
from datetime import date

from services.pricing import dollars_to_cents

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")


def _text(form, name):
    return (form.get(name) or "").strip()


def _check_name(errors, value):
    if len(value) < 2 or len(value) > 100:
        errors["full_name"] = "Please enter your name (2-100 characters)."


def _check_email(errors, value):
    if not EMAIL_RE.match(value) or len(value) > 150:
        errors["email"] = "Please enter a valid email address."


def _check_new_password(errors, password, confirm):
    if len(password) < 8:
        errors["password"] = "Use at least 8 characters."
    elif not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors["password"] = "Use at least one letter and one number."
    if password != confirm:
        errors["confirm_password"] = "The two passwords do not match."


def validate_login(form):
    errors = {}
    cleaned = {"email": _text(form, "email").lower()}
    password = form.get("password") or ""
    if not cleaned["email"]:
        errors["email"] = "Enter your email."
    if not password:
        errors["password"] = "Enter your password."
    cleaned["password"] = password  # never trimmed: spaces can be part of a password
    return errors, cleaned


def validate_registration(form):
    """Traveler sign-up."""
    errors = {}
    cleaned = {
        "full_name": _text(form, "full_name"),
        "email": _text(form, "email").lower(),
    }
    _check_name(errors, cleaned["full_name"])
    _check_email(errors, cleaned["email"])
    password = form.get("password") or ""
    _check_new_password(errors, password, form.get("confirm_password") or "")
    cleaned["password"] = password
    return errors, cleaned


def validate_guide_profile(form, country_ids):
    """The guide part of a form: country, languages, bio, daily price.

    country_ids: the ids that exist in the database (so a fake id is refused).
    Used by guide sign-up AND by the guide's "edit profile" page.
    """
    errors = {}
    cleaned = {
        "languages": _text(form, "languages"),
        "bio": _text(form, "bio"),
        "price": _text(form, "price_per_day"),
    }

    try:
        cleaned["country_id"] = int(form.get("country_id", ""))
    except ValueError:
        cleaned["country_id"] = None
    if cleaned["country_id"] not in country_ids:
        errors["country_id"] = "Choose the country where you guide."

    languages = [lang.strip() for lang in cleaned["languages"].split(",") if lang.strip()]
    if not languages or len(cleaned["languages"]) > 150:
        errors["languages"] = "List at least one language, separated by commas."
    cleaned["languages"] = ", ".join(languages)

    if len(cleaned["bio"]) < 30 or len(cleaned["bio"]) > 1000:
        errors["bio"] = "Write a short bio (30-1000 characters)."

    cents = dollars_to_cents(cleaned["price"])
    if cents is None or cents < 1000 or cents > 100000:
        errors["price_per_day"] = "Enter a daily price between $10 and $1,000."
    cleaned["price_per_day_cents"] = cents
    return errors, cleaned


def validate_review(form):
    errors = {}
    cleaned = {"comment": _text(form, "comment")}
    try:
        cleaned["rating"] = int(form.get("rating", ""))
    except ValueError:
        cleaned["rating"] = None
    if cleaned["rating"] not in (1, 2, 3, 4, 5):
        errors["rating"] = "Choose between 1 and 5 stars."
    if len(cleaned["comment"]) < 10 or len(cleaned["comment"]) > 1000:
        errors["comment"] = "Tell other travelers a little more (10-1000 characters)."
    return errors, cleaned


def validate_guide_registration(form, country_ids):
    """Guide sign-up = account fields + guide profile fields."""
    errors, cleaned = validate_registration(form)
    profile_errors, profile = validate_guide_profile(form, country_ids)
    errors.update(profile_errors)
    cleaned.update(profile)
    return errors, cleaned


# ---------------------------------------------------------------------------
# Checkout: the people travelling (one form block per flight seat)
# Field names: traveler-0-full_name, traveler-0-birth_date, ... traveler-1-...
# ---------------------------------------------------------------------------
NAME_RE = re.compile(r"^[A-Za-zÀ-ÿ' .-]{2,80}$")
PASSPORT_RE = re.compile(r"^[A-Z0-9]{6,9}$")   # 6-9 letters/digits, like "LR1234567"


def _date(text):
    """'2027-04-16' -> date, or None if it is not a real date."""
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def validate_travelers(form, count, trip_start, passport_deadline, country):
    """Check the travelers' details and the entry conditions boxes.

    count             : how many travelers (= flight seats, or 1 without a flight)
    passport_deadline : the passport must be valid at least until this date
    country           : the trip's country (insurance / conditions boxes)
    Returns (errors, cleaned) where cleaned["travelers"] is a list of dicts
    ready for create_booking().
    """
    errors, travelers = {}, []
    for i in range(count):
        def key(name):
            return f"traveler-{i}-{name}"
        person = {
            "full_name": " ".join(_text(form, key("full_name")).split()),   # also removes double spaces
            "birth_date": _date(_text(form, key("birth_date"))),
            "passport_number": _text(form, key("passport_number")).replace(" ", "").upper(),
            "passport_expiry": _date(_text(form, key("passport_expiry"))),
        }
        if not NAME_RE.match(person["full_name"]):
            errors[key("full_name")] = "Write the name exactly as in the passport (letters only)."
        born = person["birth_date"]
        if born is None or born >= trip_start or (trip_start - born).days > 120 * 365:
            errors[key("birth_date")] = "Enter a valid date of birth."
        if not PASSPORT_RE.match(person["passport_number"]):
            errors[key("passport_number")] = "6 to 9 letters or digits, as printed in the passport."
        expiry = person["passport_expiry"]
        if expiry is None:
            errors[key("passport_expiry")] = "Enter the passport's expiry date."
        elif expiry < passport_deadline:
            errors[key("passport_expiry")] = (f"Must be valid until at least {passport_deadline.strftime('%d %b %Y')} "
                                              "(6 months after you come back). Renew it first.")
        travelers.append(person)

    numbers = [p["passport_number"] for p in travelers if p["passport_number"]]
    if len(numbers) != len(set(numbers)):
        errors["travelers"] = "Two travelers can't have the same passport number."

    # Entry conditions of the country (shown as tick boxes on the page)
    if country.requires_insurance and form.get("has_insurance") != "yes":
        errors["has_insurance"] = f"{country.name} asks every visitor for travel health insurance."
    if country.entry_type == "conditional" and form.get("checked_conditions") != "yes":
        errors["checked_conditions"] = "Please confirm you meet the entry conditions above."
    return errors, {"travelers": travelers}


def validate_message(form):
    """A chat message: 1 to 1000 characters after trimming."""
    body = (form.get("body") or "").strip()
    if not body:
        return {"body": "Write a message first."}, {"body": body}
    if len(body) > 1000:
        return {"body": "Messages can be up to 1000 characters."}, {"body": body}
    return {}, {"body": body}
