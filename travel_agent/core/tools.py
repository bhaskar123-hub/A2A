# =============================================================================
# COMPONENT 2: A2A Client Tools
# =============================================================================
# PURPOSE:
#   Two plain Python functions the ADK agent can call as tools.
#
#   When the user asks "find me flights", the ADK LLM picks call_flight_agent.
#   When the user asks "find me hotels",  the ADK LLM picks call_hotel_agent.
#
#   Each function:
#     1. Opens an HTTP connection to the target A2A server
#     2. Sends the user's question as an A2A task
#     3. Waits for the response
#     4. Pulls out the answer text and returns it
#
# WHY PLAIN FUNCTIONS?
#   Google ADK automatically turns any plain Python function into a tool.
#   The LLM reads the function name + docstring to decide which to call.
#   No special decorator needed — just add them to tools=[...] in the agent.
#
# USED BY:
#   core/agent.py  ->  tools=[call_flight_agent, call_hotel_agent]
# =============================================================================

from a2a.client import ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest


# Server addresses — must match the ports in each agent's server.py
FLIGHT_SERVER_URL = "http://localhost:8001"
HOTEL_SERVER_URL  = "http://localhost:8002"


async def _send_task(server_url: str, user_query: str) -> str:
    """
    Core helper that handles the full A2A call to any server.

    We keep this as a separate function so both tools share
    the same logic — only the URL is different.

    Step-by-step:
      1. Create an A2A client by passing the server URL directly
         (the SDK fetches the Agent Card + picks the right transport internally)
      2. Wrap the user's text in an A2A message envelope
      3. Send it and wait for the response
      4. Pull the answer text out of the response
      5. Return the text
    """

    # Step 1 — create the A2A client using just the server URL
    #
    # WHY URL string and not AgentCard object?
    #   When you pass a URL string, create_client calls create_from_url()
    #   internally which fetches the card AND sets up the correct transport.
    #   When you pass an AgentCard directly, the SDK strictly requires
    #   protocol_binding to be set on the card — if it's missing it raises
    #   "no compatible transports found".
    #   Passing the URL avoids that entirely.
    #
    # streaming=False — wait for the complete answer, not partial chunks
    config = ClientConfig(streaming=False)
    client = await create_client(agent=server_url, client_config=config)

    # Step 2 — wrap the user's plain text into an A2A message
    # Role.ROLE_USER tells the server this message comes from a user
    message = new_text_message(user_query, role=Role.ROLE_USER)
    request = SendMessageRequest(message=message)

    # Step 3 — send the request and collect the response
    # Even for non-streaming we use "async for" because the SDK
    # always returns an async iterator (it may yield one or more chunks)
    response_text = ""
    async for response in client.send_message(request):

        # Step 4 — dig into the response to find the answer text
        # The response wraps a Task, which has Artifacts, which have Parts
        # Our executor always puts the answer in the first artifact, first part
        if response.task and response.task.artifacts:
            first_artifact = response.task.artifacts[0]
            if first_artifact.parts:
                response_text = first_artifact.parts[0].text
                break  # we have what we need — stop iterating

    # Step 5 — close the client cleanly
    await client.close()

    # If something went wrong and we got no text back, say so clearly
    if not response_text:
        return "No response received from the agent."

    return response_text


# =============================================================================
# The two tools the ADK agent can call
# =============================================================================
# IMPORTANT: the docstrings below are read by the LLM.
# They are what the LLM uses to decide WHICH tool to call.
# Write them in plain English describing when to use each tool.
# =============================================================================

async def call_flight_agent(query: str) -> str:
    """
    Send a flight-related request to the Flight Agent and get the answer.

    Use this tool for any request about:
    - Searching for available flights between airports
    - Checking seat availability on a flight
    - Getting flight prices or fare breakdowns

    Args:
        query: The user's flight-related question in plain English.
               Example: "Find flights from JFK to CDG on 2025-06-20"
    """
    return await _send_task(FLIGHT_SERVER_URL, query)


async def call_hotel_agent(query: str) -> str:
    """
    Send a hotel-related request to the Hotel Agent and get the answer.

    Use this tool for any request about:
    - Searching for hotels in a city
    - Checking room availability at a hotel
    - Getting hotel room prices or stay costs

    Args:
        query: The user's hotel-related question in plain English.
               Example: "Find hotels in Paris from 2025-06-21 to 2025-06-25"
    """
    return await _send_task(HOTEL_SERVER_URL, query)
