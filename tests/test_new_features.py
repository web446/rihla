"""Version 3 features: travelers' details, booking confirmation, messages,
smart suggestions and the data behind the map / live boxes."""
import json
import re
from datetime import date

from models import Booking, Conversation, Flight, GuideProfile, Message, Stay
from services.booking import BookingError, create_booking, passport_deadline
from services.suggestions import ideas_for, tips_for_trip
from tests.base import RihlaTestCase


class TravelerDetailsTests(RihlaTestCase):
    """Checkout asks for one traveler per seat and checks the passports."""

    def setUp(self):
        super().setUp()
        self.flight = Flight.query.filter_by(flight_number="ME311", depart_date=date(2027, 4, 16)).first()
        self.login("traveler@rihla.test", "Traveler123!")
        self.csrf = self.token()

    def choose_flight(self, flight, seats):
        slug = flight.country.slug
        self.client.post(f"/me/plan/{slug}/flight", data={"csrf_token": self.csrf, "action": "choose",
                                                          "item_id": flight.id, "quantity": seats})

    def pay(self, travelers, **extra):
        data = {"csrf_token": self.csrf, "confirm_simulated": "yes", **travelers, **extra}
        return self.client.post("/me/checkout", data=data)

    def test_one_form_per_seat(self):
        self.choose_flight(self.flight, 3)
        page = self.page("/me/checkout")
        self.assertIn("Traveler 3", page)
        self.assertNotIn("Traveler 4", page)
        self.assertIn('value="Maya Khoury"', page)               # traveler 1 = the person booking

    def test_passport_must_be_valid_6_months_after_return(self):
        self.choose_flight(self.flight, 1)
        form = self.traveler_form(1)
        form["traveler-0-passport_expiry"] = "2027-05-01"        # return is 23 Apr 2027: too soon
        response = self.pay(form)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Must be valid until at least 23 Oct 2027", response.get_data(as_text=True))
        self.assertEqual(Booking.query.filter_by(start_date=self.flight.depart_date).count(), 0)

    def test_bad_names_dates_and_numbers_are_refused(self):
        self.choose_flight(self.flight, 1)
        form = {"traveler-0-full_name": "<script>", "traveler-0-birth_date": "2030-01-01",
                "traveler-0-passport_number": "12", "traveler-0-passport_expiry": "not a date"}
        response = self.pay(form)
        self.assertEqual(response.status_code, 400)
        self.assertIn("4 field(s)", response.get_data(as_text=True))

    def test_same_passport_twice_is_refused(self):
        self.choose_flight(self.flight, 2)
        form = self.traveler_form(2)
        form["traveler-1-passport_number"] = form["traveler-0-passport_number"]
        self.assertEqual(self.pay(form).status_code, 400)

    def test_georgia_needs_the_insurance_box(self):
        georgia = Flight.query.filter_by(flight_number="TK823", depart_date=date(2027, 5, 14)).first()
        self.choose_flight(georgia, 1)
        self.assertEqual(self.pay(self.traveler_form(1)).status_code, 400)
        response = self.pay(self.traveler_form(1), has_insurance="yes")
        self.assertEqual(response.status_code, 302)

    def test_booking_saves_travelers_and_shows_passports_masked(self):
        self.choose_flight(self.flight, 2)
        response = self.pay(self.traveler_form(2, start=4567))
        booking = Booking.query.order_by(Booking.id.desc()).first()
        self.assertEqual([t.passport_number for t in booking.travelers], ["LR0004567", "LR0004568"])
        page = self.page(response.location)
        self.assertIn(booking.reference, page)
        self.assertIn("•••• 4567", page)
        self.assertNotIn("LR0004567", page)                     # never the full number

    def test_service_wants_one_traveler_per_seat(self):
        maya = self.user("traveler@rihla.test")
        with self.assertRaises(BookingError):
            create_booking(maya, [{"type": "flight", "id": self.flight.id, "quantity": 2}],
                           self.flight.depart_date, self.flight.return_date,
                           travelers=[{"full_name": "Only One", "birth_date": date(1990, 1, 1),
                                       "passport_number": "AB123456", "passport_expiry": date(2035, 1, 1)}])

    def test_passport_deadline_handles_short_months(self):
        self.assertEqual(passport_deadline(date(2027, 8, 31)), date(2028, 2, 29))   # leap year
        self.assertEqual(passport_deadline(date(2026, 8, 31)), date(2027, 2, 28))
        self.assertEqual(passport_deadline(date(2027, 4, 23)), date(2027, 10, 23))


class ConfirmationTests(RihlaTestCase):
    """The booking confirmation page and the calendar file."""

    def setUp(self):
        super().setUp()
        self.maya = self.user("traveler@rihla.test")
        self.booking = Booking.query.filter_by(traveler_id=self.maya.id).filter(Booking.start_date > date.today()).first()

    def test_owner_sees_reference_itinerary_and_travelers(self):
        self.login("traveler@rihla.test", "Traveler123!")
        page = self.page(f"/me/trips/{self.booking.id}")
        self.assertRegex(self.booking.reference, r"^RH-[A-Z2-9]{6}$")
        for text in (self.booking.reference, "Itinerary", "Rami Khoury", "•••• 4321", "Before you go", "data-weather"):
            self.assertIn(text, page)

    def test_other_travelers_get_404(self):
        self.login("lara@rihla.test", "Traveler123!")
        self.assertEqual(self.client.get(f"/me/trips/{self.booking.id}").status_code, 404)
        self.assertEqual(self.client.get(f"/me/trips/{self.booking.id}/calendar.ics").status_code, 404)

    def test_calendar_file(self):
        self.login("traveler@rihla.test", "Traveler123!")
        response = self.client.get(f"/me/trips/{self.booking.id}/calendar.ics")
        text = response.get_data(as_text=True)
        self.assertEqual(response.mimetype, "text/calendar")
        self.assertIn("DTSTART;VALUE=DATE:" + self.booking.start_date.strftime("%Y%m%d"), text)
        self.assertIn(self.booking.reference, text)

    def test_references_are_unique(self):
        references = [b.reference for b in Booking.query.all()]
        self.assertEqual(len(references), len(set(references)))


class MessageTests(RihlaTestCase):
    """Chat between travelers and guides."""

    def setUp(self):
        super().setUp()
        self.lina = GuideProfile.query.join(GuideProfile.user).filter_by(email="lina@rihla.test").first()

    def send(self, url, body):
        return self.client.post(url, data={"csrf_token": self.token(url), "body": body})

    def test_traveler_starts_a_chat_and_the_guide_answers(self):
        self.login("traveler@rihla.test", "Traveler123!")
        response = self.send(f"/messages/guide/{self.lina.id}", "Hello Lina, are you free in April?")
        self.assertEqual(response.status_code, 302)
        chat = Conversation.query.filter_by(guide_id=self.lina.id).one()
        url = f"/messages/{chat.id}"

        # Opening the guide's page again goes to the SAME conversation (never two)
        self.assertTrue(self.client.get(f"/messages/guide/{self.lina.id}").location.endswith(url))
        last_id = chat.messages[-1].id

        self.logout()
        self.login("lina@rihla.test", "Guide123!")
        self.assertIn('aria-label="1 unread"', self.page("/messages/"))
        self.assertIn("are you free in April?", self.page(url))
        self.send(url, "Yes, from the 10th!")

        self.logout()
        self.login("traveler@rihla.test", "Traveler123!")
        new = json.loads(self.page(f"{url}/new?after={last_id}"))
        self.assertEqual([m["body"] for m in new], ["Yes, from the 10th!"])
        self.assertFalse(new[0]["mine"])

    def test_strangers_cannot_read_a_chat(self):
        chat = Conversation.query.first()                    # Maya <-> Aram (seed)
        self.login("lara@rihla.test", "Traveler123!")
        self.assertEqual(self.client.get(f"/messages/{chat.id}").status_code, 404)
        self.assertEqual(self.client.get(f"/messages/{chat.id}/new").status_code, 404)
        self.logout()
        self.login("lina@rihla.test", "Guide123!")           # another guide
        self.assertEqual(self.client.get(f"/messages/{chat.id}").status_code, 404)
        self.logout()
        self.login("admin@rihla.test", "Admin123!")
        self.assertEqual(self.client.get("/messages/").status_code, 403)

    def test_only_approved_guides_can_be_messaged(self):
        pending = GuideProfile.query.filter_by(status="pending").first()
        self.login("traveler@rihla.test", "Traveler123!")
        self.assertEqual(self.client.get(f"/messages/guide/{pending.id}").status_code, 404)

    def test_guides_cannot_start_chats(self):
        self.login("lina@rihla.test", "Guide123!")
        self.assertEqual(self.client.get(f"/messages/guide/{self.lina.id}").status_code, 403)

    def test_empty_or_long_messages_are_refused(self):
        self.login("traveler@rihla.test", "Traveler123!")
        count = Message.query.count()
        self.assertEqual(self.send(f"/messages/guide/{self.lina.id}", "   ").status_code, 400)
        self.assertEqual(self.send(f"/messages/guide/{self.lina.id}", "x" * 1001).status_code, 400)
        self.assertEqual(Message.query.count(), count)

    def test_messages_are_escaped(self):
        self.login("traveler@rihla.test", "Traveler123!")
        self.send(f"/messages/guide/{self.lina.id}", "<script>alert(1)</script>")
        chat = Conversation.query.filter_by(guide_id=self.lina.id).one()
        page = self.page(f"/messages/{chat.id}")
        self.assertNotIn("<script>alert(1)", page)
        self.assertIn("&lt;script&gt;", page)


class SuggestionTests(RihlaTestCase):

    def test_ideas_have_reasons_and_a_flight_soon(self):
        ideas = ideas_for(None, today=date(2026, 12, 1))
        self.assertEqual(len(ideas), 3)
        for idea in ideas:
            self.assertTrue(idea["reasons"])
            self.assertLessEqual((idea["flight"].depart_date - date(2026, 12, 1)).days, 120)

    def test_visited_countries_are_not_called_new(self):
        maya = self.user("traveler@rihla.test")                 # Turkey (past) and Malaysia (upcoming)
        for idea in ideas_for(maya, today=date(2026, 12, 1), limit=6):
            new = "A country you haven't visited with us yet" in idea["reasons"]
            self.assertEqual(new, idea["country"].slug not in ("turkey", "malaysia"))

    def test_trip_tips(self):
        armenia = Flight.query.filter_by(flight_number="ME311", depart_date=date(2027, 6, 11)).first()  # $380
        stay = Stay.query.filter_by(name="Tufenkian Historic Yerevan Hotel").first()                     # $140, 4.6★
        trip = {"country": armenia.country, "start": armenia.depart_date,
                "items": {"flight": (armenia, 2), "stay": (stay, 7)}}
        text = " ".join(t["text"] for t in tips_for_trip(trip, today=date(2026, 12, 1)))
        self.assertIn("would save you $100.00 in total", text)      # the $330 flight: 2 x $50
        self.assertIn("speaks Arabic", text)                         # no guide yet
        self.assertIn("visa on arrival", text)


class LiveDataPageTests(RihlaTestCase):
    """The country page gives the browser everything the live boxes and the map need."""

    def test_country_page_has_map_weather_money_and_wikipedia(self):
        page = self.page("/countries/armenia")
        for text in ('data-weather', 'data-lat="40.1792"', 'data-code="AMD"', 'data-wiki-auto="Armenia"',
                     'data-wiki-more="Garni Temple"', 'id="country-map"', "leaflet", "Pushkin Street 10"):
            self.assertIn(text, page)
        places = json.loads(re.search(r'id="map-data">(.*?)</script>', page, re.S).group(1))
        kinds = {p["kind"] for p in places}
        self.assertEqual(kinds, {"monument", "restaurant", "stay"})
        self.assertEqual(len(places), 13)                            # 5 monuments + 4 restaurants + 4 stays

    def test_opening_hours_are_readable(self):
        page = self.page("/countries/turkey")
        self.assertIn("Mon-Sat 07:30-01:00 · Sun 08:00-01:00", page)
        self.assertIn("Open 24 hours", page)

    def test_every_place_has_a_position(self):
        from models import Monument, Restaurant
        for model in (Monument, Restaurant, Stay):
            missing = [row.name for row in model.query.all() if row.latitude is None]
            self.assertEqual(missing, [], model.__name__)
