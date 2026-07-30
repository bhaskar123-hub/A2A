# =============================================================================
# COMPONENT 1: Agent Discovery
# =============================================================================
# PURPOSE:
#   Fetch the Agent Cards from the Flight Agent (port 8001) and Hotel Agent
#   (port 8002) at startup. Extract their names and skill descriptions.
#
#   This is what makes Option B "dynamic" —
#   the Travel Agent doesn't hardcode what Flight/Hotel agents can do.
#   Instead it READS their cards and uses those descriptions to build its
#   own system prompt. If you update a skill description on the server,
#   the Travel Agent picks it up automatically on next startup.
#
# HOW IT WORKS:
#   A2ACardResolver  ->  GET /.well-known/agent-card.json  ->  AgentCard object
#
#   We call this for both servers and return a simple dict:
#   {
#       "flight": { "url": "...", "name": "...", "skills": "..." },
#       "hotel":  { "url": "...", "name": "...", "skills": "..." },
#   }
#
# USED BY:
#   core/agent.py  — passes discovered info into the ADK agent's instruction
#   main.py        — calls discover_agents() once at startup
# =============================================================================

import httpx
from a2a.client import A2ACardResolver
from a2a.types import AgentCard


# Base URLs for the two A2A servers — must match what each server.py uses
FLIGHT_AGENT_URL = "http://localhost:8001"
HOTEL_AGENT_URL  = "http://localhost:8002"


async def _fetch_card(base_url: str) -> AgentCard:
    """
    Fetch one Agent Card from a running A2A server.

    A2ACardResolver handles the HTTP GET to /.well-known/agent-card.json
    and parses the JSON response into a typed AgentCard protobuf object.

    Raises httpx.ConnectError if the server is not running.
    """
    # httpx.AsyncClient is the async HTTP client the resolver uses internally
    async with httpx.AsyncClient() as http:
        resolver = A2ACardResolver(
            httpx_client=http,
            base_url=base_url,
            # agent_card_path defaults to /.well-known/agent-card.json
            # so we don't need to pass it explicitly
        )
        return await resolver.get_agent_card()


def _extract_skills_text(card: AgentCard) -> str:
    """
    Pull skill names + descriptions out of a card and join them as one string.

    This string gets embedded in the ADK agent's instruction so the LLM
    knows exactly what each agent can handle — in the agent's own words.

    Example output:
        "Search Flights: Find available flights between two airports..."
    """
    parts = []
    for skill in card.skills:
        # skill.name  e.g. "Search Flights"
        # skill.description  e.g. "Find available flights..."
        parts.append(f"{skill.name}: {skill.description}")
    return "\n".join(parts) if parts else card.description


async def discover_agents() -> dict:
    """
    Fetch both Agent Cards and return structured info for the system prompt.

    Called once at startup in main.py before the agent is built.

    Returns a dict shaped like:
    {
        "flight": {
            "url":    "http://localhost:8001",
            "name":   "Flight Agent",
            "skills": "Search Flights: Find available flights..."
        },
        "hotel": {
            "url":    "http://localhost:8002",
            "name":   "Hotel Agent",
            "skills": "Search Hotels: Find available hotels..."
        }
    }
    """
    print("Discovering agents...")

    # --- Fetch Flight Agent Card ---
    try:
        flight_card = await _fetch_card(FLIGHT_AGENT_URL)
        print(f"  Found: {flight_card.name}  ({FLIGHT_AGENT_URL})")
    except Exception as e:
        raise RuntimeError(
            f"Could not reach Flight Agent at {FLIGHT_AGENT_URL}.\n"
            f"Make sure it is running:  python -m flight_agent.a2a.server\n"
            f"Error: {e}"
        )

    # --- Fetch Hotel Agent Card ---
    try:
        hotel_card = await _fetch_card(HOTEL_AGENT_URL)
        print(f"  Found: {hotel_card.name}  ({HOTEL_AGENT_URL})")
    except Exception as e:
        raise RuntimeError(
            f"Could not reach Hotel Agent at {HOTEL_AGENT_URL}.\n"
            f"Make sure it is running:  python -m hotel_agent.a2a.server\n"
            f"Error: {e}"
        )

    print("Discovery complete.\n")

    # Return structured info — agent.py uses this to build the instruction
    return {
        "flight": {
            "url":    FLIGHT_AGENT_URL,
            "name":   flight_card.name,
            "skills": _extract_skills_text(flight_card),
        },
        "hotel": {
            "url":    HOTEL_AGENT_URL,
            "name":   hotel_card.name,
            "skills": _extract_skills_text(hotel_card),
        },
    }
