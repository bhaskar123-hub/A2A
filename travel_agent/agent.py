# =============================================================================
# ADK Web Entry Point
# =============================================================================
# PURPOSE:
#   This file exists specifically for the `adk web` command.
#
#   When you run `adk web` from the A2A/ root folder, ADK scans for
#   packages that contain an agent.py with a `root_agent` variable.
#   It finds this file, imports it, and serves the chat UI using root_agent.
#
# HOW ADK WEB DISCOVERS THIS:
#   adk web  (run from A2A/)
#       |
#       v
#   ADK scans for agent.py files in subfolders
#       |
#       v
#   finds travel_agent/agent.py  ->  reads root_agent
#       |
#       v
#   serves chat UI at http://localhost:8000
#
# WHY NOT asyncio.run() HERE?
#   ADK web is itself a FastAPI/uvicorn server — it already has an event loop
#   running when it imports this file. Calling asyncio.run() inside a running
#   event loop raises a RuntimeError.
#
#   Fix: use httpx in SYNC mode for discovery at import time.
#   httpx supports both async (AsyncClient) and sync (Client) — we use sync
#   here so no event loop is needed.
#
# IMPORTANT:
#   Both A2A servers must be running BEFORE you run `adk web`:
#
#   Terminal 1:  python -m flight_agent.a2a.server
#   Terminal 2:  python -m hotel_agent.a2a.server
#   Terminal 3:  adk web                              <- then this
# =============================================================================

import httpx

from travel_agent.core.builder import build_travel_agent

# Server URLs — must match each agent's server.py
FLIGHT_AGENT_URL = "http://localhost:8001"
HOTEL_AGENT_URL  = "http://localhost:8002"


def _fetch_card_sync(base_url: str) -> dict:
    """
    Fetch an Agent Card using a plain synchronous HTTP GET.

    httpx.get() is the sync version of httpx.AsyncClient.get().
    It returns a Response object — we call .json() to get a plain dict.

    The card JSON looks like:
    {
        "name": "Flight Agent",
        "description": "...",
        "skills": [{ "name": "Search Flights", "description": "..." }]
    }
    """
    response = httpx.get(f"{base_url}/.well-known/agent-card.json")
    response.raise_for_status()   # raises an error if HTTP status is not 200
    return response.json()        # returns the card as a plain Python dict


def _extract_skills(card: dict) -> str:
    """
    Pull skill names + descriptions from the raw card dict.

    Returns them joined as one string so they can be embedded
    directly into the ADK agent's instruction.

    Example output:
      "Search Flights: Find available flights between two airports..."
    """
    skills = card.get("skills", [])
    lines = [f"{s['name']}: {s['description']}" for s in skills]
    # Fall back to the top-level description if no skills are listed
    return "\n".join(lines) if lines else card.get("description", "")


def _discover_sync() -> dict:
    """
    Fetch both Agent Cards synchronously and return structured info.

    Same output shape as discover_agents() in core/discovery.py
    but uses sync HTTP — safe to call at module import time.
    """
    print("Discovering agents (sync)...")

    try:
        flight_card = _fetch_card_sync(FLIGHT_AGENT_URL)
        print(f"  Found: {flight_card['name']}  ({FLIGHT_AGENT_URL})")
    except Exception as e:
        raise RuntimeError(
            f"Could not reach Flight Agent at {FLIGHT_AGENT_URL}.\n"
            f"Run:  python -m flight_agent.a2a.server\n"
            f"Error: {e}"
        )

    try:
        hotel_card = _fetch_card_sync(HOTEL_AGENT_URL)
        print(f"  Found: {hotel_card['name']}  ({HOTEL_AGENT_URL})")
    except Exception as e:
        raise RuntimeError(
            f"Could not reach Hotel Agent at {HOTEL_AGENT_URL}.\n"
            f"Run:  python -m hotel_agent.a2a.server\n"
            f"Error: {e}"
        )

    print("Discovery complete.\n")

    return {
        "flight": {
            "url":    FLIGHT_AGENT_URL,
            "name":   flight_card["name"],
            "skills": _extract_skills(flight_card),
        },
        "hotel": {
            "url":    HOTEL_AGENT_URL,
            "name":   hotel_card["name"],
            "skills": _extract_skills(hotel_card),
        },
    }


# -----------------------------------------------------------------------------
# Run sync discovery at import time — safe because no event loop needed.
# -----------------------------------------------------------------------------
discovered_agents = _discover_sync()

# -----------------------------------------------------------------------------
# Build the ADK agent using the discovered card info.
# `root_agent` is the variable name ADK web looks for — do not rename it.
# -----------------------------------------------------------------------------
root_agent = build_travel_agent(discovered_agents)
