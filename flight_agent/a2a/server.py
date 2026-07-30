# =============================================================================
# COMPONENT 2: A2A Server — Agent Card + HTTP Routes + Startup
# =============================================================================
# PURPOSE:
#   This file does three things:
#
#   A) AGENT CARD — defines what this agent can do, so other agents can
#      discover it. The Travel Agent fetches this card from:
#        GET http://localhost:8001/.well-known/agent.json
#      and uses it to decide "yes, this agent handles flight requests".
#
#   B) HTTP ROUTES — wires up two endpoints:
#        /.well-known/agent.json  -> returns the Agent Card (discovery)
#        /                        -> JSON-RPC endpoint (receives tasks)
#
#   C) STARTUP — launches a uvicorn ASGI server on port 8001
#
# ARCHITECTURE:
#   Travel Agent (client)
#       |
#       |-- GET  /.well-known/agent.json   <- "what can you do?"
#       |-- POST /                         <- "do this task for me"
#                  |
#            DefaultRequestHandler
#                  |
#            FlightAgentExecutor.execute()
#                  |
#            LangGraph ReAct Agent
# =============================================================================

import os
import uvicorn
from dotenv import load_dotenv
from starlette.applications import Starlette

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill

# Import path updated: flight_agent.agent_executor -> flight_agent.a2a.agent_executor
from flight_agent.a2a.agent_executor import FlightAgentExecutor

load_dotenv()

# =============================================================================
# SECTION A: AGENT CARD
# =============================================================================
# The Agent Card is a JSON document that answers: "What is this agent?"
#
# The Travel Agent fetches this at startup and its LLM reads the skill
# descriptions to decide which agent to route each user request to.
#
# Key fields:
#   name        -> human-readable agent name
#   description -> overall purpose (LLM uses this for routing decisions)
#   url         -> where this agent is running
#   skills      -> specific capabilities (each has id + description)
# =============================================================================

AGENT_URL = "http://localhost:8001"

agent_card = AgentCard(
    name="Flight Agent",
    description=(
        "Searches for available flights, checks seat availability, "
        "and provides full price breakdowns. Handles flight booking queries "
        "between airports on specific dates."
    ),
    version="1.0.0",

    # supported_interfaces is how A2A advertises WHERE this agent is reachable.
    # AgentInterface holds the URL — AgentCard itself has no direct url field.
    # protocol_binding="JSONRPC" tells the client factory which transport
    # this server speaks — without it the client raises "no compatible transports"
    supported_interfaces=[AgentInterface(url=AGENT_URL, protocol_binding="JSONRPC")],

    # streaming=False means we return one complete response, not partial chunks
    capabilities=AgentCapabilities(streaming=False),

    # Skills = user-facing capabilities the Travel Agent can route to.
    # The LLM reads these descriptions — write them in plain English.
    skills=[
        AgentSkill(
            id="search_flights",
            name="Search Flights",
            description=(
                "Find available flights between two airports on a given date. "
                "Checks seat availability and returns full price breakdowns. "
                "Use this for any flight, airfare, or plane travel request."
            ),
            tags=["flights", "airfare", "travel", "booking"],
        )
    ],
)


# =============================================================================
# SECTION B: REQUEST HANDLER
# =============================================================================
# DefaultRequestHandler is the a2a-sdk's built-in plumbing. It:
#   - Receives a JSON-RPC task request at POST /
#   - Validates and parses the A2A protocol envelope
#   - Calls FlightAgentExecutor.execute() with a clean RequestContext
#   - Collects events from the EventQueue and returns them to the caller
#
# InMemoryTaskStore tracks in-flight tasks by task ID in RAM.
# =============================================================================

request_handler = DefaultRequestHandler(
    agent_executor=FlightAgentExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=agent_card,
)


# =============================================================================
# SECTION C: STARLETTE APP + ROUTES
# =============================================================================
# create_agent_card_routes() -> GET /.well-known/agent.json
# create_jsonrpc_routes()    -> POST / (task submission endpoint)
# =============================================================================

routes = [
    *create_agent_card_routes(agent_card),
    *create_jsonrpc_routes(request_handler, "/"),
]

app = Starlette(routes=routes)


# =============================================================================
# SECTION D: ENTRY POINT
# =============================================================================
# Run with:  python -m flight_agent.a2a.server
# =============================================================================

if __name__ == "__main__":
    print("=" * 55)
    print("   Flight Agent — A2A Server")
    print("   Listening on http://localhost:8001")
    print("   Agent Card : http://localhost:8001/.well-known/agent-card.json")
    print("=" * 55)

    uvicorn.run(app, host="127.0.0.1", port=8001)
