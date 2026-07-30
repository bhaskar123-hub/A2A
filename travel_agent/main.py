# =============================================================================
# COMPONENT 4: CLI Entry Point
# =============================================================================
# PURPOSE:
#   Interactive command-line interface for the Travel Agent.
#   This file ties all three components together and runs the chat loop.
#
# STARTUP SEQUENCE (runs once):
#   1. Load GROQ_API_KEY from .env
#   2. discover_agents()       <- fetch Agent Cards from port 8001 + 8002
#   3. build_travel_agent()    <- create ADK agent with dynamic instruction
#   4. Set up ADK Runner       <- ADK plumbing that manages sessions
#   5. Create a session        <- one session per CLI run (keeps context)
#
# CONVERSATION LOOP (runs for every user message):
#   user types something
#       |
#       v
#   runner.run_async()         <- ADK takes over, runs the LLM + tools
#       |
#       |-- LLM reads instruction + tool docstrings
#       |-- decides which tool(s) to call
#       |-- calls call_flight_agent and/or call_hotel_agent
#       |-- each tool sends an A2A task to the right server
#       |-- tool returns the answer text to the LLM
#       |-- LLM composes a final response
#       |
#       v
#   event.is_final_response()  <- ADK signals "I'm done"
#       |
#       v
#   print the answer to the user
#
# NOTE ON ASYNC:
#   Everything here is async because:
#     - ADK's runner.run_async() is an async generator
#     - Our A2A client tools use httpx (async HTTP)
#   We use asyncio.run() as the entry point so the CLI stays simple.
#
# PREREQUISITES — both servers must be running before starting this:
#   Terminal 1:  python -m flight_agent.a2a.server
#   Terminal 2:  python -m hotel_agent.a2a.server
#   Terminal 3:  python -m travel_agent.main
# =============================================================================

import asyncio
import os

from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from travel_agent.core.discovery import discover_agents
from travel_agent.core.builder import build_travel_agent


# App name and user ID are required by ADK to namespace sessions.
# For this CLI demo, we use fixed values.
APP_NAME = "travel_agent"
USER_ID  = "traveler"


async def run():
    # ------------------------------------------------------------------
    # STEP 1: Load environment variables
    # GROQ_API_KEY must be in .env at the root A2A/ folder
    # ------------------------------------------------------------------
    load_dotenv()
    if not os.getenv("GROQ_API_KEY"):
        raise ValueError("GROQ_API_KEY not found in .env file")

    # ------------------------------------------------------------------
    # STEP 2: Discover both Agent Cards
    # This fetches /.well-known/agent-card.json from each server and
    # extracts the skill descriptions we'll inject into the instruction.
    # ------------------------------------------------------------------
    discovered_agents = await discover_agents()

    # ------------------------------------------------------------------
    # STEP 3: Build the ADK Travel Agent
    # The instruction is built dynamically from the discovered card info.
    # ------------------------------------------------------------------
    agent = build_travel_agent(discovered_agents)

    # ------------------------------------------------------------------
    # STEP 4: Set up ADK Runner + Session
    #
    # InMemorySessionService  — stores conversation history in RAM
    #                           (resets when the CLI exits)
    #
    # Runner                  — the ADK component that drives the agent:
    #                           receives a user message, runs the LLM,
    #                           handles tool calls, returns events
    #
    # session                 — one session per CLI run so the agent
    #                           remembers earlier messages in this chat
    # ------------------------------------------------------------------
    session_service = InMemorySessionService()

    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
    )

    # ------------------------------------------------------------------
    # STEP 5: Print welcome banner
    # ------------------------------------------------------------------
    print("=" * 55)
    print("   Travel Agent  (Google ADK + A2A)")
    print("=" * 55)
    print("Agents available:")
    print(f"  - {discovered_agents['flight']['name']}  ({discovered_agents['flight']['url']})")
    print(f"  - {discovered_agents['hotel']['name']}  ({discovered_agents['hotel']['url']})")
    print("\nType your travel request below. Type 'exit' to quit.")
    print("-" * 55)

    # ------------------------------------------------------------------
    # STEP 6: Conversation loop
    # ------------------------------------------------------------------
    while True:

        # Read user input
        user_input = input("\nYou: ").strip()

        if user_input.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        if not user_input:
            continue

        # Wrap the user's text in an ADK Content object
        # role="user" tells the LLM this is a human message
        user_message = types.Content(
            role="user",
            parts=[types.Part(text=user_input)],
        )

        print("\n[Travel Agent thinking...]\n")

        # Run the agent — this is an async generator that yields events
        # as the agent works through the LLM loop + tool calls
        final_response = ""

        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session.id,
            new_message=user_message,
        ):
            # ADK fires many events during a run (tool calls, LLM steps, etc.)
            # We only care about the final response event
            if event.is_final_response():
                if event.content and event.content.parts:
                    final_response = event.content.parts[0].text

        print(f"Agent: {final_response}")
        print("-" * 55)


if __name__ == "__main__":
    asyncio.run(run())
