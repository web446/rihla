"""The step-by-step "Plan your trip" pages (blueprints/traveler.py -> plan())."""
from datetime import date

from models import Flight, GuideProfile, Stay
from tests.base import RihlaTestCase


class PlanWizardTests(RihlaTestCase):

    def setUp(self):
        super().setUp()
        self.flight = Flight.query.filter_by(flight_number="ME311", depart_date=date(2027, 4, 16)).first()
        self.stay = Stay.query.filter_by(name="Paris Hotel Yerevan").first()
        self.guide = self.user("guide@rihla.test").guide_profile
        self.login("traveler@rihla.test", "Traveler123!")
        self.csrf = self.token()

    def choose(self, step, item_id, quantity=None):
        data = {"csrf_token": self.csrf, "action": "choose", "item_id": item_id}
        if quantity:
            data["quantity"] = quantity
        return self.client.post(f"/me/plan/armenia/{step}", data=data)

    def test_visitors_are_sent_to_log_in(self):
        self.logout()
        response = self.client.get("/me/plan/armenia/flight")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    def test_unknown_step_or_country_is_404(self):
        self.assertEqual(self.client.get("/me/plan/armenia/pizza").status_code, 404)
        self.assertEqual(self.client.get("/me/plan/atlantis/flight").status_code, 404)

    def test_each_step_page_opens(self):
        for step in ("flight", "stay", "guide"):
            self.assertEqual(self.client.get(f"/me/plan/armenia/{step}").status_code, 200)

    def test_three_steps_build_the_same_trip_as_the_basket(self):
        # flight: 2 seats -> dates come from the flight, then the next step is "stay"
        response = self.choose("flight", self.flight.id, 2)
        self.assertTrue(response.location.endswith("/me/plan/armenia/stay"))
        nights = (self.flight.return_date - self.flight.depart_date).days
        # stay and guide need no quantity: nights and guide days follow the trip dates
        self.assertTrue(self.choose("stay", self.stay.id).location.endswith("/me/plan/armenia/guide"))
        self.assertTrue(self.choose("guide", self.guide.id).location.endswith("/me/basket"))
        basket_page = self.page("/me/basket")
        self.assertIn(f"{nights} night(s)", basket_page)
        self.assertIn("2 day(s)", basket_page)               # guide: 2 days unless the traveler picks more

    def test_traveler_picks_the_guide_days(self):
        self.choose("flight", self.flight.id, 1)
        nights = (self.flight.return_date - self.flight.depart_date).days
        self.choose("guide", self.guide.id, 4)
        self.assertIn("4 day(s)", self.page("/me/basket"))
        self.choose("guide", self.guide.id, 99)                  # never more days than the trip has
        self.assertIn(f"{nights + 1} day(s)", self.page("/me/basket"))

    def test_skip_moves_on_without_adding_anything(self):
        response = self.client.post("/me/plan/armenia/flight", data={"csrf_token": self.csrf, "action": "skip"})
        self.assertTrue(response.location.endswith("/me/plan/armenia/stay"))
        self.assertIn("Your basket is empty", self.page("/me/basket"))

    def test_too_many_seats_are_refused(self):
        response = self.choose("flight", self.flight.id, 50)
        self.assertTrue(response.location.endswith("/me/plan/armenia/flight"))
        self.assertIn("Your basket is empty", self.page("/me/basket"))

    def test_item_from_another_country_is_refused(self):
        turkish = Stay.query.filter(Stay.country_id != self.stay.country_id).first()
        self.choose("stay", turkish.id)
        self.assertIn("Your basket is empty", self.page("/me/basket"))

    def test_pending_guide_cannot_be_chosen(self):
        pending = GuideProfile.query.filter_by(status="pending").first()
        self.choose("guide", pending.id)
        self.assertIn("Your basket is empty", self.page("/me/basket"))

    def test_changing_to_a_shorter_flight_shortens_the_stay(self):
        long_flight = Flight.query.filter(Flight.country_id == self.stay.country_id,
                                          Flight.id != self.flight.id).first()
        self.choose("flight", self.flight.id, 1)
        self.choose("stay", self.stay.id)
        self.choose("flight", long_flight.id, 1)           # dates change, the stay must still fit
        response = self.client.get("/me/checkout")
        self.assertIn(response.status_code, (200, 302))
        nights = (long_flight.return_date - long_flight.depart_date).days
        self.assertIn(f"{max(nights, 1)} night(s)", self.page("/me/basket"))

    def test_full_booking_through_the_steps(self):
        self.choose("flight", self.flight.id, 1)
        self.choose("stay", self.stay.id)
        response = self.client.post("/me/checkout", data={"csrf_token": self.csrf, "confirm_simulated": "yes",
                                                          **self.traveler_form(1)})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/me/trips", response.location)
