"""Pages anyone can see (no login needed): homepage, countries, guides."""
import re

from flask import Blueprint, abort, g, jsonify, redirect, render_template, request, url_for

from extensions import db
from models import Flight, GuideProfile, Review, Stay
from services import basket, search, suggestions
from services.pricing import dollars_to_cents, estimate_trip_cost, format_money

public_bp = Blueprint("public", __name__)

# A CSS "poster" (colours + emoji) for each country, used instead of photos
# so the site works offline during the demo. See static/css/style.css.
POSTER_ICONS = {"turkey": "🕌", "armenia": "⛪", "egypt": "🐪", "jordan": "🏜️", "georgia": "🏔️", "malaysia": "🌴"}


@public_bp.app_context_processor
def inject_globals():
    """Variables available in EVERY template."""
    from blueprints.messages import unread_count   # imported here to avoid a circular import
    user = g.get("user")
    is_traveler = user is not None and user.role == "traveler"
    return {"poster_icons": POSTER_ICONS, "month_names": search.MONTH_NAMES,
            "basket_count": basket.count() if is_traveler else 0,
            "unread_messages": unread_count(user)}


DAY_NAMES = {"Mo": "Mon", "Tu": "Tue", "We": "Wed", "Th": "Thu", "Fr": "Fri", "Sa": "Sat", "Su": "Sun"}


@public_bp.app_template_filter("opening_hours")
def opening_hours_text(hours):
    """OpenStreetMap hours -> easy English: "Mo-Su 11:00-22:00" -> "Every day 11:00-22:00"."""
    if not hours:
        return ""
    if hours.strip() == "24/7":
        return "Open 24 hours"
    text = hours.replace("Mo-Su", "Every day")
    for short, name in DAY_NAMES.items():
        text = re.sub(rf"\b{short}\b", name, text)
    return text.replace("; ", " · ")


def int_arg(name, low, high, default=None):
    """Read a whole number from the URL (?name=5). Out of range or not a number -> default."""
    try:
        value = int(request.args.get(name, ""))
    except ValueError:
        return default
    return value if low <= value <= high else default


@public_bp.route("/")
def home():
    countries = search.all_countries()
    # "Rated by real travelers": only guides that already have reviews
    top_guides = [row for row in search.guides_with_ratings(limit=8) if row[1] is not None][:4]
    return render_template("public/home.html", countries=countries, top_guides=top_guides,
                           interests=search.all_interests(), ideas=suggestions.ideas_for(g.user))


@public_bp.route("/countries")
def countries():
    # The homepage widget can pick one destination: go straight to its page.
    destination = request.args.get("to")
    if destination:
        country = search.get_country(destination)
        if country:
            return redirect(url_for("public.country", slug=country.slug))

    # Read and check the filters from the URL (they are just GET parameters).
    filters = {
        "month": int_arg("month", 1, 12),
        "days": int_arg("days", 1, 30, default=7),
        "travelers": int_arg("travelers", 1, 9, default=1),
        "budget": request.args.get("budget", "").strip(),
        "interest": request.args.get("interest", "").strip().lower(),
        "no_visa": request.args.get("no_visa") == "1",   # checkbox: no visa needed in advance
    }
    budget_cents = dollars_to_cents(filters["budget"]) if filters["budget"] else None
    interests = search.all_interests()
    if filters["interest"] not in interests:
        filters["interest"] = ""

    results = search.search_countries(
        month=filters["month"], max_budget_cents=budget_cents, days=filters["days"],
        interests=[filters["interest"]] if filters["interest"] else None, travelers=filters["travelers"],
        no_visa_only=filters["no_visa"],
    )
    return render_template("public/countries.html", results=results, filters=filters, interests=interests)


@public_bp.route("/countries/<slug>")
def country(slug):
    country = search.get_country(slug)
    if country is None:
        abort(404)
    stays = search.search_stays(country)
    monuments = sorted(country.monuments, key=lambda m: m.entry_cost_cents)
    restaurants = sorted(country.restaurants, key=lambda r: r.avg_meal_cost_cents)
    return render_template(
        "public/country.html",
        country=country,
        flights=search.upcoming_flights(country),
        stays=stays,
        guides=search.guides_with_ratings(country),
        monuments=monuments,
        restaurants=restaurants,
        map_places=map_places(monuments, restaurants, stays),
    )


def map_places(monuments, restaurants, stays):
    """Everything with a position, as simple dicts for the map (static/js/map.js).

    The page puts this list in a <script type="application/json"> tag; Jinja's
    tojson filter escapes it, so a name can never break the page.
    """
    places = []
    for m in monuments:
        if m.latitude is not None:
            places.append({"kind": "monument", "id": m.id, "name": m.name, "city": m.city,
                           "lat": m.latitude, "lng": m.longitude,
                           "detail": "Free entry" if m.entry_cost_cents == 0
                           else f"Entry {format_money(m.entry_cost_cents)}"})
    for r in restaurants:
        if r.latitude is not None:
            places.append({"kind": "restaurant", "id": r.id, "name": r.name, "city": r.city,
                           "lat": r.latitude, "lng": r.longitude, "approx": r.location_is_approximate,
                           "detail": f"Must try: {r.must_try_dish} · ≈ {format_money(r.avg_meal_cost_cents)}",
                           "address": r.address, "hours": opening_hours_text(r.opening_hours), "website": r.website})
    for s in stays:
        if s.latitude is not None:
            places.append({"kind": "stay", "id": s.id, "name": s.name, "city": s.city,
                           "lat": s.latitude, "lng": s.longitude, "approx": s.location_is_approximate,
                           "detail": f"{format_money(s.price_per_night_cents)} / night · {s.rating}★"})
    return places


@public_bp.route("/credits")
def credits():
    """Who took each photo, under which licence (required by Creative Commons licences)."""
    return render_template("public/credits.html", countries=search.all_countries())


@public_bp.route("/guides/<int:guide_id>")
def guide_profile(guide_id):
    guide = db.session.get(GuideProfile, guide_id)
    if guide is None or guide.status != "approved":  # pending/rejected guides are invisible
        abort(404)
    reviews = db.session.execute(
        db.select(Review).where(Review.guide_id == guide.id).order_by(Review.created_at.desc())
    ).scalars().all()
    return render_template("public/guide.html", guide=guide, reviews=reviews,
                           average=guide.average_rating(), count=len(reviews))


@public_bp.route("/api/estimate")
def api_estimate():
    """JSON for the trip calculator (called with fetch() from calculator.js).

    Example: /api/estimate?country=italy&flight_id=2&stay_id=3&nights=6
             &guide_id=1&guide_days=2&monument_ids=1,4&days=7&travelers=2
    Every id must belong to the chosen country, otherwise it is ignored.
    """
    country = search.get_country(request.args.get("country", ""))
    if country is None:
        return jsonify({"error": "Unknown country"}), 404

    def item(model, arg):
        obj = db.session.get(model, int_arg(arg, 1, 10**9) or 0)
        return obj if obj is not None and obj.country_id == country.id else None

    guide = item(GuideProfile, "guide_id")
    if guide is not None and guide.status != "approved":
        guide = None
    monument_ids = {int(x) for x in request.args.get("monument_ids", "").split(",") if x.strip().isdigit()}
    monuments = [m for m in country.monuments if m.id in monument_ids]

    estimate = estimate_trip_cost(
        country=country,
        flight=item(Flight, "flight_id"),
        stay=item(Stay, "stay_id"),
        nights=int_arg("nights", 0, 60, default=0),
        guide=guide,
        guide_days=int_arg("guide_days", 0, 30, default=0),
        monuments=monuments,
        days=int_arg("days", 0, 60, default=0),
        travelers=int_arg("travelers", 1, 9, default=1),
    )
    # Add ready-to-show text so the JavaScript does not need to format money.
    for line in estimate["lines"]:
        line["total"] = format_money(line["total_cents"])
    estimate["total"] = format_money(estimate["total_cents"])
    return jsonify(estimate)
