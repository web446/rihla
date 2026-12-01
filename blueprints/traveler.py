"""Traveler-only pages: trip basket, simulated checkout, My Trips, cancel.

Every route has @role_required("traveler"), and every booking is looked up
together with g.user.id, so a traveler can only ever see or change their
OWN bookings.
"""
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for

from extensions import db
from models import Booking, BookingItem
from security import is_safe_next_url, role_required
import places
from services import basket, search, suggestions
from services.booking import BookingError, cancel_booking, create_booking, passport_deadline
from services.reviews import ReviewError, can_review, create_review, review_problem
from validators import validate_review, validate_travelers

traveler_bp = Blueprint("traveler", __name__, url_prefix="/me")

# Allowed quantity for each item type: (smallest, largest, what it counts)
QUANTITY_LIMITS = {"flight": (1, 9, "seats"), "stay": (1, 30, "nights"), "guide": (1, 14, "days")}


def _read_quantity(item_type, text):
    low, high, unit = QUANTITY_LIMITS[item_type]
    try:
        value = int(text)
    except (TypeError, ValueError):
        return None, f"Please enter a number of {unit}."
    if not low <= value <= high:
        return None, f"Choose between {low} and {high} {unit}."
    return value, None


# ---------------------------------------------------------------------------
# Basket
# ---------------------------------------------------------------------------
def _validated_item(item_type, item_id_text, quantity_text):
    """Check one item the traveler wants to add. Returns (object, quantity, error)."""
    if item_type not in basket.MODELS:
        return None, None, "That item can't be booked."
    quantity, error = _read_quantity(item_type, quantity_text)
    try:
        obj = db.session.get(basket.MODELS[item_type], int(item_id_text or ""))
    except ValueError:
        obj = None
    if obj is None or (item_type == "guide" and obj.status != "approved"):
        error = "That item is no longer available."
    elif item_type == "flight" and (obj.depart_date <= date.today() or obj.seats_available < (quantity or 1)):
        error = f"Only {obj.seats_available} seat(s) left on that flight."
    return obj, quantity, error


@traveler_bp.route("/basket/add", methods=["POST"])
@role_required("traveler")
def basket_add():
    back = request.form.get("next", "")
    back = back if is_safe_next_url(back) else url_for("public.home")
    obj, quantity, error = _validated_item(request.form.get("item_type"), request.form.get("item_id"),
                                           request.form.get("quantity"))
    if error:
        flash(error, "danger")
        return redirect(back)

    if basket.add(request.form.get("item_type"), obj, quantity):
        flash("Your basket had items from another country, so we started a new trip.", "warning")
    flash("Added to your trip.", "success")
    return redirect(url_for("traveler.basket_view"))


@traveler_bp.route("/basket")
@role_required("traveler")
def basket_view():
    trip = basket.details()
    return render_template("traveler/basket.html", trip=trip, today=date.today(),
                           tips=suggestions.tips_for_trip(trip))


@traveler_bp.route("/basket/update", methods=["POST"])
@role_required("traveler")
def basket_update():
    """Change quantities and (when there is no flight) the trip dates."""
    trip = basket.details()
    if trip is None:
        return redirect(url_for("traveler.basket_view"))
    for item_type, (obj, _) in trip["items"].items():
        quantity, error = _read_quantity(item_type, request.form.get(f"qty_{item_type}"))
        if error:
            flash(error, "danger")
            return redirect(url_for("traveler.basket_view"))
        basket.add(item_type, obj, quantity)
    if not trip["dates_fixed"]:
        basket.set_dates(request.form.get("start", ""), request.form.get("end", ""))
    flash("Trip updated.", "success")
    return redirect(url_for("traveler.basket_view"))


@traveler_bp.route("/basket/remove/<item_type>", methods=["POST"])
@role_required("traveler")
def basket_remove(item_type):
    if item_type in basket.MODELS:
        basket.remove(item_type)
    return redirect(url_for("traveler.basket_view"))


# ---------------------------------------------------------------------------
# "Plan your trip": the step-by-step way to build a trip
#   step 1 flight  ->  step 2 stay  ->  step 3 guide  ->  step 4 review and pay (the basket)
# Each step shows the options for ONE thing, with one "Choose" button per card.
# Choices are saved in the same basket as before, and the final booking still goes
# through create_booking(), so every safety rule is unchanged.
# ---------------------------------------------------------------------------
PLAN_STEPS = ("flight", "stay", "guide")


def _trip_nights(trip):
    """Nights of the trip once the flight fixed the dates (None before that)."""
    if trip and trip["start"] and trip["end"]:
        return (trip["end"] - trip["start"]).days
    return None


def _fit_to_dates():
    """After a (new) flight, shorten the stay / guide days so they fit the trip dates."""
    trip = basket.details()
    nights = _trip_nights(trip)
    if nights is None:
        return
    limits = {"stay": max(nights, 1), "guide": min(nights + 1, 14)}
    for item_type, limit in limits.items():
        if item_type in trip["items"]:
            obj, quantity = trip["items"][item_type]
            if quantity > limit:
                basket.add(item_type, obj, limit)


@traveler_bp.route("/plan/<slug>/<step>", methods=["GET", "POST"])
@role_required("traveler")
def plan(slug, step):
    country = search.get_country(slug)
    if country is None or step not in PLAN_STEPS:
        abort(404)
    position = PLAN_STEPS.index(step)
    following = (url_for("traveler.plan", slug=country.slug, step=PLAN_STEPS[position + 1])
                 if position + 1 < len(PLAN_STEPS) else url_for("traveler.basket_view"))

    if request.method == "POST":
        if request.form.get("action") == "skip":
            return redirect(following)
        quantity = request.form.get("quantity")
        if step != "flight":
            nights = _trip_nights(basket.details()) if basket.get_raw()["country_id"] == country.id else None
            nights = 3 if nights is None else nights
            if step == "stay":                    # one night per night of the trip
                quantity = str(max(nights, 1))
            else:                                 # the traveler picks the guide days (at most the trip's days)
                try:
                    wanted = int(request.form.get("quantity", 2))
                except ValueError:
                    wanted = 2
                quantity = str(max(1, min(wanted, nights + 1, 14)))
        obj, quantity, error = _validated_item(step, request.form.get("item_id"), quantity)
        if error or obj.country_id != country.id:
            flash(error or "That item is not in this country.", "danger")
            return redirect(url_for("traveler.plan", slug=country.slug, step=step))
        if basket.add(step, obj, quantity):
            flash("You had a trip to another country in your basket, so we started a new one.", "warning")
        if step == "flight":
            _fit_to_dates()
        return redirect(following)

    trip = basket.details()
    if trip and trip["country"].id != country.id:
        trip = None                                # a basket from another country is not shown here
    # How many guide days the traveler can choose: 1 .. the trip's days (max 14)
    max_guide_days = min((_trip_nights(trip) or 2) + 1, 14)
    context = {"country": country, "step": step, "steps": PLAN_STEPS, "position": position,
               "max_guide_days": max_guide_days,
               "trip": trip, "nights": _trip_nights(trip), "following": following,
               # Smart tips (services/suggestions.py). With nothing chosen yet: tips for the country.
               "tips": suggestions.tips_for_trip(trip or {"country": country, "items": {}, "start": None})}
    if step == "flight":
        context["flights"] = search.upcoming_flights(country)
    elif step == "stay":
        context["stays"] = search.search_stays(country)
    else:
        context["guides"] = search.guides_with_ratings(country)
    return render_template("traveler/plan.html", **context)


# ---------------------------------------------------------------------------
# Simulated checkout
# ---------------------------------------------------------------------------
def _traveler_count(trip):
    """One traveler form per flight seat; a trip without a flight has 1 traveler."""
    if "flight" in trip["items"]:
        return trip["items"]["flight"][1]
    return 1


@traveler_bp.route("/checkout", methods=["GET", "POST"])
@role_required("traveler")
def checkout():
    trip = basket.details()
    if trip is None:
        flash("Your trip basket is empty.", "info")
        return redirect(url_for("public.countries"))
    if not trip["start"] or not trip["end"]:
        flash("Please choose your trip dates first.", "warning")
        return redirect(url_for("traveler.basket_view"))

    count = _traveler_count(trip)
    deadline = passport_deadline(trip["end"])
    page = {"trip": trip, "count": count, "deadline": deadline, "tips": suggestions.tips_for_trip(trip)}

    if request.method == "GET":
        # The first traveler is usually the person booking: fill in their name.
        return render_template("traveler/checkout.html", errors={},
                               values={"traveler-0-full_name": g.user.full_name}, **page)

    # 1. Travelers' details and entry conditions (checked on the SERVER, see validators.py)
    errors, cleaned = validate_travelers(request.form, count, trip["start"], deadline, trip["country"])
    # 2. The "payment": no card, no real money. The traveler just confirms.
    if request.form.get("confirm_simulated") != "yes":
        errors["confirm_simulated"] = "Please tick the box to confirm this simulated payment."
    if errors:
        return render_template("traveler/checkout.html", errors=errors, values=request.form, **page), 400

    try:
        # THE shared booking function: commission, seats and rules are all in services/booking.py.
        booking = create_booking(g.user, trip["booking_items"], trip["start"], trip["end"],
                                 travelers=cleaned["travelers"])
    except BookingError as error:
        flash(str(error), "danger")
        return redirect(url_for("traveler.basket_view"))

    basket.clear()      # (the confirmation page itself says "Booking confirmed", no flash needed)
    return redirect(url_for("traveler.trip_detail", booking_id=booking.id, new=1))


# ---------------------------------------------------------------------------
# My Trips
# ---------------------------------------------------------------------------
@traveler_bp.route("/trips")
@role_required("traveler")
def trips():
    bookings = db.session.execute(
        db.select(Booking).where(Booking.traveler_id == g.user.id)   # ONLY this user's bookings
        .order_by(Booking.start_date)
    ).scalars().all()
    today = date.today()
    groups = {
        "upcoming": [b for b in bookings if b.status == "confirmed" and b.start_date > today],
        "past": [b for b in bookings if b.status == "confirmed" and b.start_date <= today][::-1],
        "cancelled": [b for b in bookings if b.status == "cancelled"],
    }
    return render_template("traveler/trips.html", groups=groups, today=today,
                           new_id=request.args.get("new", type=int),
                           can_review=lambda item: can_review(item, g.user))


def _own_booking(booking_id):
    """The booking, ONLY if it belongs to the logged-in traveler (else 404)."""
    booking = db.session.get(Booking, booking_id)
    if booking is None or booking.traveler_id != g.user.id:
        abort(404)       # same answer for "doesn't exist" and "not yours"
    return booking


def _weather_place(booking):
    """(city, latitude, longitude) for the weather: where the flight lands, else the main city."""
    flight_line = booking.item("flight")
    if flight_line and flight_line.flight.to_city in places.CITY_COORDS:
        city = flight_line.flight.to_city
        return (city, *places.CITY_COORDS[city])
    country = booking.country
    return (country.main_city, country.latitude, country.longitude)


@traveler_bp.route("/trips/<int:booking_id>")
@role_required("traveler")
def trip_detail(booking_id):
    """The booking confirmation: reference, itinerary, travelers, checklist, weather."""
    booking = _own_booking(booking_id)
    city, lat, lng = _weather_place(booking)
    return render_template("traveler/trip.html", b=booking, today=date.today(), just_booked=request.args.get("new"),
                           weather={"city": city, "lat": lat, "lng": lng},
                           deadline=passport_deadline(booking.end_date))


@traveler_bp.route("/trips/<int:booking_id>/calendar.ics")
@role_required("traveler")
def trip_calendar(booking_id):
    """The trip as a calendar file (.ics): opens in Google Calendar, Outlook or the phone's calendar."""
    booking = _own_booking(booking_id)
    country = booking.country.name if booking.country else "Trip"
    details = "\\n".join(f"{item.title} ({item.quantity} {item.unit})" for item in booking.items)
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Rihla//Trips//EN",
        "BEGIN:VEVENT",
        f"UID:{booking.reference}@rihla",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART;VALUE=DATE:{booking.start_date.strftime('%Y%m%d')}",
        # In the calendar format the end date of an all-day event is the day AFTER the last day
        f"DTEND;VALUE=DATE:{(booking.end_date + timedelta(days=1)).strftime('%Y%m%d')}",
        f"SUMMARY:Rihla trip to {country} ({booking.reference})",
        f"DESCRIPTION:{details}",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return Response("\r\n".join(lines) + "\r\n", mimetype="text/calendar",
                    headers={"Content-Disposition": f"attachment; filename=rihla-{booking.reference}.ics"})


@traveler_bp.route("/trips/review/<int:item_id>", methods=["GET", "POST"])
@role_required("traveler")
def review(item_id):
    """Rate the guide of a finished trip (stars + comment)."""
    item = db.session.get(BookingItem, item_id)
    problem = review_problem(item, g.user)
    if problem:
        flash(problem, "warning")
        return redirect(url_for("traveler.trips"))

    if request.method == "GET":
        return render_template("traveler/review.html", item=item, errors={}, values={})

    errors, cleaned = validate_review(request.form)
    if errors:
        return render_template("traveler/review.html", item=item, errors=errors, values=cleaned), 400
    try:
        create_review(item.id, g.user, cleaned["rating"], cleaned["comment"])
    except ReviewError as error:
        flash(str(error), "warning")
        return redirect(url_for("traveler.trips"))
    flash(f"Thanks! Your review of {item.guide.user.full_name} is live.", "success")
    return redirect(url_for("traveler.trips"))


@traveler_bp.route("/trips/<int:booking_id>/cancel", methods=["POST"])
@role_required("traveler")
def cancel(booking_id):
    try:
        booking = cancel_booking(db.session.get(Booking, booking_id), g.user)
        flash(f"Trip {booking.reference} was cancelled. Any flight seats were released.", "info")
    except BookingError as error:
        flash(str(error), "danger")
    return redirect(url_for("traveler.trips"))
