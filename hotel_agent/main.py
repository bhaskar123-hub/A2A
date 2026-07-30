import os
os.environ["CREWAI_TELEMETRY_OPT_OUT"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

from dotenv import load_dotenv
from hotel_agent.core.agent import build_hotel_agents, run_hotel_crew

load_dotenv()

BOOKING_KEYWORDS = {
    "hotel", "hotels", "room", "rooms", "book", "booking",
    "stay", "night", "nights", "check-in", "check-out",
    "guest", "guests", "paris", "availability", "price", "find", "search",
}

HELP_MESSAGE = (
    "I am a Hotel Booking Assistant for Paris hotels.\n\n"
    "I can help you with:\n"
    "  - Searching hotels by city and dates\n"
    "  - Checking room availability\n"
    "  - Getting full price breakdowns\n\n"
    "Try: 'Find hotels in Paris from 2025-06-21 to 2025-06-25 for 2 guests'"
)


def is_booking_request(text: str) -> bool:
    lowered = text.lower()
    return any(kw in lowered for kw in BOOKING_KEYWORDS)


def _on_step(step):
    # Module-level so Pydantic can serialize it by reference (no closure warning).
    try:
        tool_name = getattr(step, "tool", None)
        tool_input = getattr(step, "tool_input", "")
        if tool_name:
            inp = str(tool_input)[:120] if tool_input else ""
            print(f"  [Tool called]  {tool_name}  <-  {inp}")
    except Exception:
        pass  # never crash the crew run over a display glitch


def run():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not found in .env file")

    researcher, specialist = build_hotel_agents(api_key)

    print("=" * 55)
    print("   Hotel Booking Agent (Standalone - CrewAI)")
    print("=" * 55)
    print("Type your request below. Type 'exit' to quit.\n")
    print("Example: Find hotels in Paris from 2025-06-21 to 2025-06-25 for 2 guests\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("exit", "quit"):
            break
        if not user_input:
            continue

        if not is_booking_request(user_input):
            print(f"\nAgent: {HELP_MESSAGE}\n")
            print("-" * 55)
            continue

        print("\n[Crew working...]\n")

        try:
            result = run_hotel_crew(researcher, specialist, user_input, step_callback=_on_step)
            print(f"\nAgent: {result}\n")
        except Exception:
            print(f"\nAgent: {HELP_MESSAGE}\n")
        print("-" * 55)


if __name__ == "__main__":
    run()
