"""Smart suggestions: small, explainable tips built from OUR data.

No AI and no guessing: every suggestion is a simple rule you can read below,
and every sentence says WHY it is suggested ("warm in April", "$40 cheaper").

ideas_for(user)    -> 3 destinations for the homepage ("Ideas for you")
tips_for_trip(trip) -> tips shown while planning, on the review page and at checkout
"""
from datetime import date, timedelta

from extensions import db
from models import Booking
from services.pricing import estimate_trip_cost, format_money
from services.search import all_countries, guides_with_ratings, search_stays, upcoming_flights

MONTHS = ["", "January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def _visited_country_ids(user):
    """Countries where this traveler already has a confirmed trip."""
    if user is None or user.role != "traveler":
        return set()
    bookings = db.session.execute(
        db.select(Booking).where(Booking.traveler_id == user.id, Booking.status == "confirmed")
    ).scalars().all()
    return {b.country.id for b in bookings if b.country}


def ideas_for(user=None, today=None, limit=3):
    """The best destinations for the next 4 months, each with its reasons.

    Points (the highest total wins):
      +3  the cheapest flight leaves in a warm month there
      +2  the traveler has never booked this country
      +1  no visa to arrange in advance
      +popularity with Lebanese travelers (1-5) / 2
    Ties: the cheaper trip first.
    """
    today = today or date.today()
    window_end = today + timedelta(days=120)
    visited = _visited_country_ids(user)
    ideas = []
    for country in all_countries():
        flights = [f for f in upcoming_flights(country, on_or_after=today + timedelta(days=1))
                   if f.depart_date <= window_end]
        if not flights:
            continue                       # nothing bookable soon: don't suggest it
        flight = min(flights, key=lambda f: f.price_cents)
        days = (flight.return_date - flight.depart_date).days + 1
        stays = search_stays(country)
        cheapest_stay = min(stays, key=lambda s: s.price_per_night_cents) if stays else None
        estimate = estimate_trip_cost(country=country, flight=flight, stay=cheapest_stay,
                                      nights=days - 1, days=days)

        warm = flight.depart_date.month in country.warm_month_list()
        new_to_user = bool(visited) and country.id not in visited
        score = (3 if warm else 0) + (2 if new_to_user else 0) \
            + (1 if country.no_visa_in_advance else 0) + country.popularity / 2

        reasons = []
        if warm:
            reasons.append(f"Warm in {MONTHS[flight.depart_date.month]}")
        reasons.append(f"Flight from {format_money(flight.price_cents)} on {flight.depart_date.strftime('%d %b')}")
        if new_to_user:
            reasons.append("A country you haven't visited with us yet")
        elif country.no_visa_in_advance:
            reasons.append(country.entry_label)
        ideas.append({"country": country, "flight": flight, "days": days, "score": score,
                      "estimate_cents": estimate["total_cents"], "reasons": reasons})

    ideas.sort(key=lambda idea: (-idea["score"], idea["estimate_cents"]))
    return ideas[:limit]


def tips_for_trip(trip, today=None):
    """Tips for the trip being planned (basket.details()), most useful first.

    Each tip: {"icon", "text", "link_step"}; link_step = a "Plan your trip"
    step to open (flight / stay / guide) or None.
    """
    if not trip:
        return []
    today = today or date.today()
    country, items = trip["country"], trip["items"]
    tips = []

    # 1. A cheaper flight (same country, enough seats, at least $10 less per seat)
    if "flight" in items:
        chosen, seats = items["flight"]
        cheaper = [f for f in upcoming_flights(country, on_or_after=today + timedelta(days=1))
                   if f.seats_available >= seats and chosen.price_cents - f.price_cents >= 1000]
        if cheaper:
            best = min(cheaper, key=lambda f: f.price_cents)
            saving = (chosen.price_cents - best.price_cents) * seats
            tips.append({"icon": "✈️", "link_step": "flight",
                         "text": f"The {best.depart_date.strftime('%d %b')} flight ({best.airline}) would save you "
                                 f"{format_money(saving)} in total."})
    else:
        flights = upcoming_flights(country, on_or_after=today + timedelta(days=1))
        if flights:
            cheapest = min(flights, key=lambda f: f.price_cents)
            tips.append({"icon": "✈️", "link_step": "flight",
                         "text": f"Flights from Beirut start at {format_money(cheapest.price_cents)} per seat."})

    # 2. A better-value stay: rated at least as well, at least $10 cheaper per night
    if "stay" in items:
        chosen, nights = items["stay"]
        better = [s for s in search_stays(country)
                  if s.rating >= chosen.rating and chosen.price_per_night_cents - s.price_per_night_cents >= 1000]
        if better:
            best = min(better, key=lambda s: s.price_per_night_cents)
            saving = (chosen.price_per_night_cents - best.price_per_night_cents) * nights
            tips.append({"icon": "🛏️", "link_step": "stay",
                         "text": f"{best.name} is rated {best.rating}★ too and would save you {format_money(saving)}."})

    # 3. Guide: suggest the best-rated one who speaks Arabic, or remind that you can message yours
    if "guide" in items:
        guide = items["guide"][0]
        tips.append({"icon": "💬", "link_step": None,
                     "text": f"You can message {guide.user.full_name.split()[0]} before the trip from the guide's "
                             "profile: ask about the plan, meeting point or food."})
    else:
        speakers = guides_with_ratings(country, language="Arabic")
        rated = [row for row in speakers if row[1] is not None] or speakers
        if rated:
            guide, rating, count = rated[0]
            stars = f", rated {rating}★" if rating else ""
            tips.append({"icon": "🧭", "link_step": "guide",
                         "text": f"{guide.user.full_name} speaks Arabic{stars}, from "
                                 f"{format_money(guide.price_per_day_cents)} a day."})

    # 4. Season: is the trip in a warm month?
    start = trip.get("start")
    if start:
        month = MONTHS[start.month]
        if start.month in country.warm_month_list():
            tips.append({"icon": "☀️", "link_step": None, "text": f"{month} is a warm month in {country.name}."})
        else:
            tips.append({"icon": "🧥", "link_step": None,
                         "text": f"{month} is outside {country.name}'s warm season: pack a jacket."})

    # 5. Entry rules for a Lebanese passport
    if country.requires_insurance:
        tips.append({"icon": "🛂", "link_step": None,
                     "text": f"{country.name} asks for travel health insurance: have it before you fly."})
    elif country.entry_type == "conditional":
        tips.append({"icon": "⚠️", "link_step": None, "text": country.entry_notes})
    elif country.entry_type == "visa_on_arrival":
        tips.append({"icon": "🛂", "link_step": None, "text": f"{country.name}: visa on arrival at the airport."})
    return tips
