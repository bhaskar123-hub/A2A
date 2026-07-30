# Mock flight data — replaces a real flights API
# Three dicts mirror a typical booking DB: routes, seat inventory, pricing

FLIGHTS_DB = {
    ("JFK", "CDG", "2025-06-20"): [
        {
            "flight_id": "AF1234",
            "airline": "Air France",
            "origin": "JFK",
            "destination": "CDG",
            "departure": "2025-06-20T10:30:00",
            "arrival": "2025-06-21T00:05:00",
            "duration": "7h35m",
            "stops": 0,
            "available_classes": ["economy", "business", "first"],
        },
        {
            "flight_id": "DL4521",
            "airline": "Delta Airlines",
            "origin": "JFK",
            "destination": "CDG",
            "departure": "2025-06-20T18:00:00",
            "arrival": "2025-06-21T08:30:00",
            "duration": "8h30m",
            "stops": 0,
            "available_classes": ["economy", "business"],
        },
        {
            "flight_id": "BA0117",
            "airline": "British Airways",
            "origin": "JFK",
            "destination": "CDG",
            "departure": "2025-06-20T22:15:00",
            "arrival": "2025-06-21T13:45:00",
            "duration": "9h30m",
            "stops": 1,
            "available_classes": ["economy"],
        },
    ],
    ("LAX", "CDG", "2025-06-20"): [
        {
            "flight_id": "AF0065",
            "airline": "Air France",
            "origin": "LAX",
            "destination": "CDG",
            "departure": "2025-06-20T15:00:00",
            "arrival": "2025-06-21T12:30:00",
            "duration": "11h30m",
            "stops": 0,
            "available_classes": ["economy", "business", "first"],
        },
    ],
}

SEAT_INVENTORY_DB = {
    ("AF1234", "economy"):  {"available": True,  "seats_left": 14},
    ("AF1234", "business"): {"available": True,  "seats_left": 3},
    ("AF1234", "first"):    {"available": False, "seats_left": 0},
    ("DL4521", "economy"):  {"available": True,  "seats_left": 27},
    ("DL4521", "business"): {"available": True,  "seats_left": 6},
    ("BA0117", "economy"):  {"available": True,  "seats_left": 52},
    ("AF0065", "economy"):  {"available": True,  "seats_left": 19},
    ("AF0065", "business"): {"available": True,  "seats_left": 4},
    ("AF0065", "first"):    {"available": True,  "seats_left": 2},
}

PRICING_DB = {
    ("AF1234", "economy"):  {"base_fare": 380,  "taxes": 72,  "fees": 18},
    ("AF1234", "business"): {"base_fare": 920,  "taxes": 145, "fees": 35},
    ("AF1234", "first"):    {"base_fare": 2100, "taxes": 310, "fees": 90},
    ("DL4521", "economy"):  {"base_fare": 340,  "taxes": 65,  "fees": 18},
    ("DL4521", "business"): {"base_fare": 870,  "taxes": 130, "fees": 35},
    ("BA0117", "economy"):  {"base_fare": 290,  "taxes": 58,  "fees": 18},
    ("AF0065", "economy"):  {"base_fare": 420,  "taxes": 80,  "fees": 18},
    ("AF0065", "business"): {"base_fare": 1050, "taxes": 160, "fees": 35},
    ("AF0065", "first"):    {"base_fare": 2400, "taxes": 350, "fees": 90},
}
