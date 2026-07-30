# =============================================================================
# COMPONENT 3: ADK Travel Agent Builder
# =============================================================================
# PURPOSE:
#   Build the Google ADK LlmAgent that acts as the orchestrator.
#
#   This agent:
#     - Talks to the user in plain English
#     - Reads the available tools and their docstrings
#     - Decides which tool(s) to call based on the user's request
#     - Combines the results into one clean response
#
# KEY DESIGN — DYNAMIC INSTRUCTION:
#   The agent's instruction (system prompt) is NOT hardcoded.
#   It is built using the real skill descriptions fetched from the
#   Agent Cards in discovery.py (Component 1).
#
#   So instead of us writing:
#     "The flight agent can search for flights..."
#
#   We inject what the Flight Agent itself advertises:
#     "Search Flights: Find available flights between two airports..."
#
#   This keeps the Travel Agent honest — it only promises what the
#   sub-agents actually say they can do.
#
# LLM CHOICE:
#   Google ADK normally uses Gemini, but we use LiteLlm to point it
#   at Groq (llama-3.3-70b-versatile) — same model as the other agents.
#   GROQ_API_KEY from .env is picked up automatically by LiteLLM.
#
# USED BY:
#   main.py  ->  agent = build_travel_agent(discovered_agents)
# =============================================================================

from google.adk.agents import LlmAgent

from travel_agent.core.tools import call_flight_agent, call_hotel_agent


def _build_instruction(discovered_agents: dict) -> str:
    """
    Build the system prompt dynamically from the discovered Agent Cards.

    'discovered_agents' is the dict returned by discover_agents()
    in discovery.py. It looks like:
    {
        "flight": { "name": "Flight Agent", "skills": "Search Flights: ..." },
        "hotel":  { "name": "Hotel Agent",  "skills": "Search Hotels: ..." },
    }

    We embed the real skill descriptions so the LLM knows exactly
    what each sub-agent can handle — straight from their Agent Cards.
    """

    # Pull out the skill text for each agent
    flight_skills = discovered_agents["flight"]["skills"]
    hotel_skills  = discovered_agents["hotel"]["skills"]

    # Build the instruction step by step so it's easy to read and edit
    instruction = f"""
You are a Travel Assistant that helps users plan trips.

You have two specialist agents available as tools:

FLIGHT AGENT — call_flight_agent
{flight_skills}

HOTEL AGENT — call_hotel_agent
{hotel_skills}

HOW TO RESPOND:
- If the user asks about flights only  -> call call_flight_agent
- If the user asks about hotels only   -> call call_hotel_agent
- If the user asks about BOTH flights and hotels in the same message
  -> call BOTH tools, then combine the results into one clear response
- If the request is not about flights or hotels
  -> politely say you can only help with flight and hotel bookings

Always be concise and present results in a clear, readable format.
Do not make up any flight or hotel data — only use what the tools return.
""".strip()

    return instruction


def build_travel_agent(discovered_agents: dict) -> LlmAgent:
    """
    Create and return the ADK LlmAgent.

    Parameters
    ----------
    discovered_agents : dict
        The output of discover_agents() from discovery.py.
        Contains the real skill descriptions read from Agent Cards.

    Returns
    -------
    LlmAgent
        Ready-to-use ADK agent. Pass this to the Runner in main.py.
    """

    # --- Step 1: Choose the LLM ---
    # Pass the model as a plain string — ADK recognises the "groq/" prefix
    # and routes through LiteLLM automatically.
    #
    # WHY NOT LiteLlm(model="groq/...") object?
    #   ADK web tries to serialize the agent to JSON for its graph UI.
    #   The LiteLlm object is not Pydantic-serializable, causing a 500 error.
    #   A plain string IS serializable — same behaviour, no crash.
    #
    # GROQ_API_KEY is read automatically from the environment by LiteLLM.
    model = "groq/llama-3.3-70b-versatile"

    # --- Step 2: Build the instruction from the real Agent Cards ---
    # This is the "dynamic" part — the system prompt reflects what
    # the sub-agents actually advertise, not what we hardcoded.
    instruction = _build_instruction(discovered_agents)

    # --- Step 3: Create the ADK agent ---
    # tools=[...] — the functions the LLM can call
    # ADK reads each function's name + docstring to understand when to use it
    agent = LlmAgent(
        name="travel_agent",
        model=model,
        instruction=instruction,
        tools=[call_flight_agent, call_hotel_agent],
    )

    return agent
