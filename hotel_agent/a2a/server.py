# =============================================================================
# COMPONENT 2: A2A Server — Agent Card + HTTP Routes + Startup
# =============================================================================
# PURPOSE:
#   A) AGENT CARD — advertises what this agent can do at:
#        GET http://localhost:8002/.well-known/agent-card.json
#      Travel Agent reads this to know "this agent handles hotel requests".
#
#   B) HTTP ROUTES — two endpoints:
#        /.well-known/agent-card.json  -> Agent Card (discovery)
#        /                             -> JSON-RPC endpoint (receives tasks)
#
#   C) STARTUP — uvicorn ASGI server on port 8002
#
# NOTE: CrewAI telemetry must be disabled BEFORE crewai is imported.
#   We do it here at the top so server.py is the true entry point.
# =============================================================================

import os
os.environ["CREWAI_TELEMETRY_OPT_OUT"] = "true"   # must be set before import crewai
os.environ["OTEL_SDK_DISABLED"] = "true"           # same — .env is too late

import uvicorn
from dotenv import load_dotenv
from starlette.applications import Starlette

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill

# Import path: hotel_agent.a2a.agent_executor
from hotel_agent.a2a.agent_executor import HotelAgentExecutor

load_dotenv()

# =============================================================================
# SECTION A: AGENT CARD
# =============================================================================
# Travel Agent fetches this card at startup and its LLM reads the skill
# description to decide: "yes, this agent handles hotel requests."
# =============================================================================

AGENT_URL = "http://localhost:8002"

agent_card = AgentCard(
    name="Hotel Agent",
    description=(
        "Searches for available hotels in Paris, checks room availability, "
        "and provides full price breakdowns including taxes and fees. "
        "Handles hotel booking queries for specific dates and guest counts."
    ),
    version="1.0.0",

    # URL lives on AgentInterface, not directly on AgentCard
    # protocol_binding="JSONRPC" tells the client factory which transport
    # this server speaks — without it the client raises "no compatible transports"
    supported_interfaces=[AgentInterface(url=AGENT_URL, protocol_binding="JSONRPC")],

    # streaming=False: one complete response, no partial chunks
    capabilities=AgentCapabilities(streaming=False),

    skills=[
        AgentSkill(
            id="search_hotels",
            name="Search Hotels",
            description=(
                "Find available hotels in a city for given check-in/check-out dates. "
                "Checks room availability and provides full price breakdowns. "
                "Use this for any hotel, accommodation, or lodging request."
            ),
            tags=["hotels", "accommodation", "lodging", "booking", "paris"],
        )
    ],
)


# =============================================================================
# SECTION B: REQUEST HANDLER
# =============================================================================

request_handler = DefaultRequestHandler(
    agent_executor=HotelAgentExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=agent_card,
)


# =============================================================================
# SECTION C: STARLETTE APP + ROUTES
# =============================================================================

routes = [
    *create_agent_card_routes(agent_card),
    *create_jsonrpc_routes(request_handler, "/"),
]

app = Starlette(routes=routes)


# =============================================================================
# SECTION D: ENTRY POINT
# Run with:  python -m hotel_agent.a2a.server
# =============================================================================

if __name__ == "__main__":
    print("=" * 55)
    print("   Hotel Agent — A2A Server")
    print("   Listening on http://localhost:8002")
    print("   Agent Card : http://localhost:8002/.well-known/agent-card.json")
    print("=" * 55)

    uvicorn.run(app, host="127.0.0.1", port=8002)
