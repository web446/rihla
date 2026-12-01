"""Real-world data for the map, the weather and "Read more on Wikipedia".

Where it comes from (looked up in December 2026):
- Coordinates, addresses and opening hours: OpenStreetMap (Nominatim search),
  © OpenStreetMap contributors, ODbL licence.
- Wikipedia article titles: checked one by one on en.wikipedia.org.

seed.py reads these dictionaries and copies the values into the database,
exactly like it does with photos.py. Nothing here is fetched while the site
runs: the LIVE parts (weather, exchange rates, Wikipedia text, extra
restaurants) are fetched by the browser, see static/js/live.js and map.js.

"approx": True means the pin shows the real neighbourhood, not an exact
building (the sample apartments are invented; a few small places are not on
OpenStreetMap).
"""

# Main city of each country: used for the live weather and to centre the map.
COUNTRY_INFO = {
    "turkey":   {"wiki": "Turkey", "city": "Istanbul", "lat": 41.0082, "lng": 28.9784},
    "armenia":  {"wiki": "Armenia", "city": "Yerevan", "lat": 40.1792, "lng": 44.4991},
    "egypt":    {"wiki": "Egypt", "city": "Cairo", "lat": 30.0444, "lng": 31.2357},
    "jordan":   {"wiki": "Jordan", "city": "Amman", "lat": 31.9539, "lng": 35.9106},
    "georgia":  {"wiki": "Georgia (country)", "city": "Tbilisi", "lat": 41.7151, "lng": 44.8271,
                 "insurance": True},   # Georgia asks visitors for travel health insurance
    "malaysia": {"wiki": "Malaysia", "city": "Kuala Lumpur", "lat": 3.1390, "lng": 101.6869},
}

# Where the flights land: the trip page shows the weather of THIS city.
CITY_COORDS = {
    "Amman": (31.9539, 35.9106),
    "Antalya": (36.8969, 30.7133),
    "Cairo": (30.0444, 31.2357),
    "Hurghada": (27.2579, 33.8116),
    "Istanbul": (41.0082, 28.9784),
    "Kuala Lumpur": (3.1390, 101.6869),
    "Sharm El Sheikh": (27.9158, 34.3300),
    "Tbilisi": (41.7151, 44.8271),
    "Yerevan": (40.1792, 44.4991),
}

# Monuments: Wikipedia article + position
MONUMENTS = {
    "Hagia Sophia": {"wiki": "Hagia Sophia", "lat": 41.00852, "lng": 28.98002},
    "Topkapi Palace": {"wiki": "Topkapı Palace", "lat": 41.01130, "lng": 28.98320},
    "Basilica Cistern": {"wiki": "Basilica Cistern", "lat": 41.00850, "lng": 28.97840},
    "Ephesus": {"wiki": "Ephesus", "lat": 37.94040, "lng": 27.33930},
    "Goreme Open-Air Museum": {"wiki": "Göreme", "lat": 38.63906, "lng": 34.84558},
    "Garni Temple": {"wiki": "Garni Temple", "lat": 40.11234, "lng": 44.73022},
    "Geghard Monastery": {"wiki": "Geghard", "lat": 40.14033, "lng": 44.81839},
    "Wings of Tatev": {"wiki": "Wings of Tatev", "lat": 39.37943, "lng": 46.25013},
    "Cascade Complex": {"wiki": "Yerevan Cascade", "lat": 40.19142, "lng": 44.51556},
    "Khor Virap": {"wiki": "Khor Virap", "lat": 39.87839, "lng": 44.57635},
    "Pyramids of Giza & the Sphinx": {"wiki": "Giza pyramid complex", "lat": 29.97916, "lng": 31.13421},
    "Grand Egyptian Museum": {"wiki": "Grand Egyptian Museum", "lat": 29.99458, "lng": 31.11907},
    "Karnak Temple": {"wiki": "Karnak", "lat": 25.71860, "lng": 32.65860},
    "Ras Mohammed National Park": {"wiki": "Ras Muhammad National Park", "lat": 27.74959, "lng": 34.23588},
    "Valley of the Kings": {"wiki": "Valley of the Kings", "lat": 25.74049, "lng": 32.60176},
    "Petra": {"wiki": "Petra", "lat": 30.32208, "lng": 35.45153},
    "Wadi Rum Protected Area": {"wiki": "Wadi Rum", "lat": 29.63923, "lng": 35.43439},
    "Jerash": {"wiki": "Jerash", "lat": 32.28124, "lng": 35.90100},
    "Amman Citadel": {"wiki": "Amman Citadel", "lat": 31.95448, "lng": 35.93671},
    "Dead Sea (Amman Beach)": {"wiki": "Dead Sea", "lat": 31.76665, "lng": 35.57768},
    "Narikala Fortress": {"wiki": "Narikala", "lat": 41.68773, "lng": 44.80911},
    "Gergeti Trinity Church": {"wiki": "Gergeti Trinity Church", "lat": 42.66239, "lng": 44.62048},
    "Jvari Monastery": {"wiki": "Jvari Monastery", "lat": 41.83834, "lng": 44.73353},
    "Uplistsikhe Cave Town": {"wiki": "Uplistsikhe", "lat": 41.96684, "lng": 44.20767},
    "Sighnaghi Town Walls": {"wiki": "Signagi", "lat": 41.62369, "lng": 45.92457},
    "Petronas Twin Towers Skybridge": {"wiki": "Petronas Towers", "lat": 3.15797, "lng": 101.71120},
    "Batu Caves": {"wiki": "Batu Caves", "lat": 3.23780, "lng": 101.68138},
    "Langkawi SkyCab": {"wiki": "Langkawi Cable Car", "lat": 6.36978, "lng": 99.66987},
    "Penang Hill Funicular": {"wiki": "Penang Hill", "lat": 5.42040, "lng": 100.27176},
}

# Restaurants: real address, opening hours (OpenStreetMap format) and website when known
RESTAURANTS = {
    "Karakoy Gulluoglu": {"lat": 41.02489, "lng": 28.98096, "address": "Kemankeş Caddesi 67, Karaköy, Istanbul",
                          "hours": "Mo-Sa 07:30-01:00; Su 08:00-01:00"},
    "Ciya Sofrasi": {"lat": 40.98935, "lng": 29.02443, "address": "Güneşlibahçe Sokağı 43, Kadıköy, Istanbul",
                     "hours": "Mo-Su 11:00-22:00", "website": "https://www.ciya.com.tr"},
    "Hafiz Mustafa 1864": {"lat": 41.03444, "lng": 28.97981, "address": "İstiklal Caddesi 121, Beyoğlu, Istanbul",
                           "hours": "24/7"},
    "Pandeli": {"lat": 41.01714, "lng": 28.97118, "address": "Yenicami Meydanı Sokağı 1, Eminönü, Istanbul",
                "website": "https://www.pandeli.com.tr"},
    "Lavash Restaurant": {"lat": 40.18307, "lng": 44.51625, "address": "Tumanyan Street 21, Kentron, Yerevan",
                          "hours": "Mo-Su 08:30-24:00",
                          "website": "https://www.yeremyanprojects.com/restaurants/lavash"},
    "Tavern Yerevan": {"lat": 40.18896, "lng": 44.52139, "address": "Teryan Street 91, Kentron, Yerevan",
                       "hours": "Mo-Su 09:30-24:00"},
    "Dolmama": {"lat": 40.18054, "lng": 44.51585, "address": "Pushkin Street 10, Kentron, Yerevan",
                "hours": "Mo-Su 11:00-24:00"},
    "Sherep": {"lat": 40.17839, "lng": 44.51111, "address": "King Pap Street, Kentron, Yerevan",
               "hours": "Mo-Su 09:30-24:00",
               "website": "https://www.yeremyanprojects.com/en/restaurants/sherep"},
    "Abou Tarek": {"lat": 30.05025, "lng": 31.23773, "address": "Champollion Street 40, Downtown Cairo"},
    "Felfela": {"lat": 30.04658, "lng": 31.23820, "address": "Moustafa Abou Hif Lane, Bab El Louk, Cairo",
                "hours": "Mo-Su 10:00-24:00", "website": "https://felfelaegypt.com"},
    "Naguib Mahfouz Cafe": {"lat": 30.04894, "lng": 31.26134, "address": "Khan el-Khalili bazaar, Islamic Cairo",
                            "approx": True},
    "Fares Seafood": {"lat": 27.86596, "lng": 34.29484, "address": "Old Market, Sharm El Sheikh", "approx": True},
    "Hashem Restaurant": {"lat": 31.95231, "lng": 35.93194, "address": "Prince Mohammad Street 2, Downtown Amman"},
    "Sufra": {"lat": 31.94928, "lng": 35.92912, "address": "Rainbow Street, Jabal Amman"},
    "Habibah Sweets": {"lat": 31.95263, "lng": 35.93238, "address": "King Hussein Street 6, Downtown Amman"},
    "Petra Kitchen": {"lat": 30.32430, "lng": 35.46785, "address": "Near the Petra Visitor Centre, Wadi Musa",
                      "approx": True},
    "Pasanauri": {"lat": 41.69628, "lng": 44.80495, "address": "Shota Nishnianidze Street, Old Tbilisi",
                  "hours": "Mo-Su 11:00-24:00"},
    "Shavi Lomi": {"lat": 41.70854, "lng": 44.80612, "address": "Zurab Kvlividze Street 30, Chughureti, Tbilisi"},
    "Cafe Littera": {"lat": 41.69022, "lng": 44.79975, "address": "Ivane Machabeli Street, Sololaki, Tbilisi",
                     "hours": "Mo-Su 13:00-23:30"},
    "Pheasant's Tears": {"lat": 41.61617, "lng": 45.92029, "address": "Nikoloz Baratashvili Street, Sighnaghi"},
    "Jalan Alor Food Street": {"lat": 3.14555, "lng": 101.70849, "address": "Jalan Alor, Bukit Bintang, Kuala Lumpur",
                               "hours": "Mo-Su 16:00-02:00"},
    "Village Park Restaurant": {"lat": 3.13776, "lng": 101.62339,
                                "address": "Jalan SS 21/37, Damansara Uptown, Petaling Jaya",
                                "hours": "Mo-Su 06:30-17:30"},
    "Penang Road Famous Teochew Chendul": {"lat": 5.41714, "lng": 100.33067,
                                           "address": "Lebuh Keng Kwee 27, George Town, Penang"},
    "Bijan": {"lat": 3.14839, "lng": 101.70597, "address": "Jalan Ceylon 3, Bukit Bintang, Kuala Lumpur",
              "hours": "Mo-Su 16:30-23:00"},
}

# Stays: position on the map (apartments are invented -> approximate area)
STAYS = {
    "Pera Palace Hotel": {"lat": 41.03105, "lng": 28.97347},
    "Sirkeci Mansion": {"lat": 41.01290, "lng": 28.97857},
    "Cappadocia Cave Suite": {"lat": 38.64209, "lng": 34.82962, "approx": True},
    "Galata Tower Loft": {"lat": 41.02564, "lng": 28.97421, "approx": True},
    "Tufenkian Historic Yerevan Hotel": {"lat": 40.17667, "lng": 44.51635},
    "Paris Hotel Yerevan": {"lat": 40.17977, "lng": 44.51047},
    "Cascade View Apartment": {"lat": 40.19142, "lng": 44.51556, "approx": True},
    "Dilijan Forest Cabin": {"lat": 40.74171, "lng": 44.87222, "approx": True},
    "Marriott Mena House": {"lat": 29.98586, "lng": 31.13275},
    "Rixos Sharm El Sheikh": {"lat": 28.00647, "lng": 34.42650},
    "Zamalek Nile View Flat": {"lat": 30.06299, "lng": 31.21963, "approx": True},
    "Luxor West Bank Guesthouse": {"lat": 25.71667, "lng": 32.60000, "approx": True},
    "The House Boutique Suites": {"lat": 31.95061, "lng": 35.91699},
    "Movenpick Resort Petra": {"lat": 30.32544, "lng": 35.46941},
    "Wadi Rum Desert Camp": {"lat": 29.57478, "lng": 35.42183, "approx": True},
    "Jabal Amman Loft": {"lat": 31.94955, "lng": 35.92610, "approx": True},
    "Rooms Hotel Tbilisi": {"lat": 41.70564, "lng": 44.78729},
    "Rooms Hotel Kazbegi": {"lat": 42.65880, "lng": 44.65068},
    "Old Tbilisi Balcony Flat": {"lat": 41.69052, "lng": 44.79802, "approx": True},
    "Sighnaghi Wine House": {"lat": 41.61899, "lng": 45.92281, "approx": True},
    "Mandarin Oriental Kuala Lumpur": {"lat": 3.15574, "lng": 101.71190},
    "The Datai Langkawi": {"lat": 6.42257, "lng": 99.67051},
    "Bukit Bintang Skyline Condo": {"lat": 3.14078, "lng": 101.69394, "approx": True},
    "George Town Heritage Shophouse": {"lat": 5.41577, "lng": 100.33643, "approx": True},
}
