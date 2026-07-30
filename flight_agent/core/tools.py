# LangGraph tools — each @tool function is callable by the ReAct agent
# Import path updated: flight_agent.database → flight_agent.core.database

from langchain_core.tools import tool
from flight_agent.core.database import FLIGHTS_DB, SEAT_INVENTORY_DB, PRICING_DB


@tool
def search_flights(origin: str, destination: str, date: str) -> str:
    """
    Search for available flights between two cities on a specific date.

    Args:
        origin:      IATA airport code of departure city (e.g. JFK, LAX)
        destination: IATA airport code of arrival city (e.g. CDG, LHR)
        date:        Travel date in YYYY-MM-DD format (e.g. 2025-06-20)

    Returns a list of available flights with airline, timing, stops, and cabin classes.
    """
    flights = FLIGHTS_DB.get((origin.upper(), destination.upper(), date), [])

    if not flights:
        return f"No flights found for {origin} -> {destination} on {date}."

    lines = [f"Found {len(flights)} flight(s):\n"]
    for f in flights:
        lines.append(
            f"  Flight {f['flight_id']} | {f['airline']}\n"
            f"    Departure : {f['departure']}  ->  Arrival: {f['arrival']}\n"
            f"    Duration  : {f['duration']} | Stops: {f['stops']}\n"
            f"    Cabins    : {', '.join(f['available_classes'])}\n"
        )
    return "\n".join(lines)


@tool
def check_seat_availability(flight_id: str, cabin_class: str) -> str:
    """
    Check seat availability for a specific flight and cabin class.

    Args:
        flight_id:   The flight ID returned from search_flights (e.g. AF1234)
        cabin_class: Cabin class to check — one of: economy, business, first

    Returns availability status and number of seats remaining.
    """
    record = SEAT_INVENTORY_DB.get((flight_id.upper(), cabin_class.lower()))

    if not record:
        return f"No availability data found for flight {flight_id} in {cabin_class}."

    if record["available"]:
        return (
            f"Flight {flight_id} | {cabin_class.title()} class: "
            f"AVAILABLE — {record['seats_left']} seat(s) remaining."
        )
    return f"Flight {flight_id} | {cabin_class.title()} class: SOLD OUT."


@tool
def get_price_breakdown(flight_id: str, cabin_class: str, passengers: str = "1") -> str:
    """
    Get a full price breakdown for a flight booking.

    Args:
        flight_id:   The flight ID returned from search_flights (e.g. AF1234)
        cabin_class: Cabin class — one of: economy, business, first
        passengers:  Number of passengers as a string (default: "1")

    Returns base fare, taxes, fees, and total cost in USD.
    """
    passengers = int(passengers)  # Groq may pass this as a string
    record = PRICING_DB.get((flight_id.upper(), cabin_class.lower()))

    if not record:
        return f"No pricing data found for flight {flight_id} in {cabin_class}."

    base  = record["base_fare"] * passengers
    taxes = record["taxes"]     * passengers
    fees  = record["fees"]      * passengers

    return (
        f"Price for {passengers} passenger(s) on {flight_id} ({cabin_class.title()}):\n"
        f"  Base Fare : ${base}\n"
        f"  Taxes     : ${taxes}\n"
        f"  Fees      : ${fees}\n"
        f"  Total     : ${base + taxes + fees} USD"
    )


flight_tools = [search_flights, check_seat_availability, get_price_breakdown]
