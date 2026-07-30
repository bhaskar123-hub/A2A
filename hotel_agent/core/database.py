# Mock hotel data — replaces a real hotels API
# Three dicts mirror a typical booking DB: hotels, room inventory, pricing

HOTELS_DB = {
    "paris": [
        {
            "hotel_id": "HTL001",
            "name": "Hotel Le Marais",
            "stars": 4,
            "area": "Le Marais",
            "room_types": ["standard", "deluxe", "suite"],
        },
        {
            "hotel_id": "HTL002",
            "name": "Budget Inn Paris",
            "stars": 2,
            "area": "Montparnasse",
            "room_types": ["standard"],
        },
        {
            "hotel_id": "HTL003",
            "name": "Grand Paris Palace",
            "stars": 5,
            "area": "Champs-Elysees",
            "room_types": ["deluxe", "suite", "penthouse"],
        },
    ]
}

ROOM_INVENTORY_DB = {
    ("HTL001", "standard"):   {"available": True,  "rooms_left": 5},
    ("HTL001", "deluxe"):     {"available": True,  "rooms_left": 2},
    ("HTL001", "suite"):      {"available": False, "rooms_left": 0},  # intentionally sold out
    ("HTL002", "standard"):   {"available": True,  "rooms_left": 11},
    ("HTL003", "deluxe"):     {"available": True,  "rooms_left": 3},
    ("HTL003", "suite"):      {"available": True,  "rooms_left": 1},
    ("HTL003", "penthouse"):  {"available": True,  "rooms_left": 1},
}

ROOM_PRICING_DB = {
    ("HTL001", "standard"):   {"per_night": 180,  "taxes": 27,  "fees": 15},
    ("HTL001", "deluxe"):     {"per_night": 280,  "taxes": 42,  "fees": 20},
    ("HTL001", "suite"):      {"per_night": 480,  "taxes": 72,  "fees": 30},
    ("HTL002", "standard"):   {"per_night":  95,  "taxes": 14,  "fees": 10},
    ("HTL003", "deluxe"):     {"per_night": 420,  "taxes": 63,  "fees": 25},
    ("HTL003", "suite"):      {"per_night": 750,  "taxes": 113, "fees": 40},
    ("HTL003", "penthouse"):  {"per_night": 1800, "taxes": 270, "fees": 90},
}
