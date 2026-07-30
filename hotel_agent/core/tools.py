# CrewAI tools — each @tool function is callable by the CrewAI agents
# Import path updated: hotel_agent.database -> hotel_agent.core.database

from crewai.tools import tool
from hotel_agent.core.database import HOTELS_DB, ROOM_INVENTORY_DB, ROOM_PRICING_DB


@tool("Search Hotels")
def search_hotels(city: str, check_in: str, check_out: str, guests: str = "1") -> str:
    """
    Search for available hotels in a city for given dates.

    Args:
        city:      City name (e.g. paris, london)
        check_in:  Check-in date in YYYY-MM-DD format (e.g. 2025-06-21)
        check_out: Check-out date in YYYY-MM-DD format (e.g. 2025-06-25)
        guests:    Number of guests (default: 1)

    Returns a list of hotels with IDs, star ratings, areas, and available room types.
    """
    guests = int(guests)
    hotels = HOTELS_DB.get(city.lower(), [])

    if not hotels:
        return f"No hotels found in {city} for {check_in} to {check_out}."

    lines = [f"Found {len(hotels)} hotel(s) in {city.title()} ({check_in} to {check_out}, {guests} guest(s)):\n"]
    for h in hotels:
        lines.append(
            f"  - {h['hotel_id']} | {h['name']} ({h['stars']} stars)\n"
            f"    Area       : {h['area']}\n"
            f"    Room types : {', '.join(h['room_types'])}\n"
        )
    return "\n".join(lines)


@tool("Check Room Availability")
def check_room_availability(hotel_id: str, room_type: str) -> str:
    """
    Check room availability for a specific hotel and room type.

    Args:
        hotel_id:  Hotel ID returned from search_hotels (e.g. HTL001)
        room_type: Room type to check -- one of: standard, deluxe, suite, penthouse

    Returns availability status and number of rooms remaining.
    """
    record = ROOM_INVENTORY_DB.get((hotel_id.upper(), room_type.lower()))

    if not record:
        return f"No availability data found for {hotel_id} - {room_type} rooms."

    if record["available"]:
        return (
            f"{hotel_id} | {room_type.title()} room: "
            f"AVAILABLE - {record['rooms_left']} room(s) remaining."
        )
    return f"{hotel_id} | {room_type.title()} room: SOLD OUT."


@tool("Get Room Pricing")
def get_room_pricing(hotel_id: str, room_type: str, nights: str, guests: str = "1") -> str:
    """
    Get a full price breakdown for a hotel room booking.

    Args:
        hotel_id:  Hotel ID returned from search_hotels (e.g. HTL001)
        room_type: Room type -- one of: standard, deluxe, suite, penthouse
        nights:    Number of nights to stay
        guests:    Number of guests (default: 1)

    Returns per-night rate, taxes, fees, and total cost in USD.
    """
    nights = int(nights)
    guests = int(guests)
    record = ROOM_PRICING_DB.get((hotel_id.upper(), room_type.lower()))

    if not record:
        return f"No pricing data found for {hotel_id} - {room_type} rooms."

    per_night = record["per_night"]
    subtotal  = per_night * nights
    taxes     = record["taxes"] * nights
    fees      = record["fees"]
    total     = subtotal + taxes + fees

    return (
        f"Price for {nights} night(s) at {hotel_id} ({room_type.title()}) for {guests} guest(s):\n"
        f"  Per Night : ${per_night}\n"
        f"  Subtotal  : ${subtotal} ({nights} nights)\n"
        f"  Taxes     : ${taxes}\n"
        f"  Fees      : ${fees}\n"
        f"  Total     : ${total} USD"
    )


hotel_tools = [search_hotels, check_room_availability, get_room_pricing]
