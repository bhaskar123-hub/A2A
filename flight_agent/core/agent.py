# Builds the LangGraph ReAct agent
# Import path updated: flight_agent.tools → flight_agent.core.tools

from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent
from flight_agent.core.tools import flight_tools


SYSTEM_PROMPT = """You are a Flight Booking Assistant. Your job is to help users find and book flights.

When a user asks about flights, follow this order:
1. Use search_flights to find available options
2. Use check_seat_availability to confirm seats are open for the cabin class
3. Use get_price_breakdown to provide a full cost summary

Always confirm the cabin class with the user if they haven't specified one.
Be concise and present results in a clear, readable format.
Only use the tools provided — do not make up flight data."""


def build_flight_agent(groq_api_key: str):
    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0,
        api_key=groq_api_key,
    )

    agent = create_react_agent(
        model=llm,
        tools=flight_tools,
        prompt=SYSTEM_PROMPT,
    )
    return agent
