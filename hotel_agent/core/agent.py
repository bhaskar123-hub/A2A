# Builds the two CrewAI agents and provides the crew runner function
# Import path updated: hotel_agent.tools -> hotel_agent.core.tools

import litellm
from crewai import Agent, Task, Crew, Process, LLM

from hotel_agent.core.tools import search_hotels, check_room_availability, get_room_pricing

# CrewAI 1.14.6 bug: injects Anthropic-only 'cache_breakpoint' field into all
# messages, including Groq calls which reject it. Strip it before every call.
_original_completion = litellm.completion

def _completion_without_cache_breakpoint(*args, **kwargs):
    for msg in kwargs.get("messages", []):
        msg.pop("cache_breakpoint", None)
    return _original_completion(*args, **kwargs)

litellm.completion = _completion_without_cache_breakpoint


def build_hotel_agents(groq_api_key: str):
    llm = LLM(
        model="groq/llama-3.3-70b-versatile",
        api_key=groq_api_key,
        temperature=0,
    )

    researcher = Agent(
        role="Hotel Researcher",
        goal="Find all hotels in the requested city and present their options clearly",
        backstory=(
            "You are an expert travel researcher with deep knowledge of hotels worldwide. "
            "You excel at finding the right accommodation for every type of traveler."
        ),
        tools=[search_hotels],
        llm=llm,
        verbose=False,
    )

    booking_specialist = Agent(
        role="Hotel Booking Specialist",
        goal="Check room availability and provide accurate pricing for the traveler's chosen options",
        backstory=(
            "You are a seasoned booking specialist who ensures travelers have all the information "
            "they need -- availability, pricing, and total costs -- before making a decision."
        ),
        tools=[check_room_availability, get_room_pricing],
        llm=llm,
        verbose=False,
    )

    return researcher, booking_specialist


def run_hotel_crew(researcher, booking_specialist, user_request: str, step_callback=None) -> str:
    # Tasks are created fresh per request because descriptions embed the user input.
    # Agents are built once (in build_hotel_agents) and reused across requests.

    task1 = Task(
        description=(
            f"The traveler's request is:\n\n{user_request}\n\n"
            "Search for hotels matching this request. "
            "List all hotel options with hotel ID, hotel name, star rating, area, "
            "and available room types."
        ),
        expected_output=(
            "A structured list of hotels including hotel_id, hotel name, "
            "star rating, area, and available room types."
        ),
        agent=researcher,
    )

    task2 = Task(
        description=(
            "Using the hotels found by the researcher, check room availability "
            "and obtain pricing details. Cover at least one room type per hotel "
            "where available. Present total stay cost including taxes and fees."
        ),
        expected_output=(
            "For each hotel option provide:\n"
            "- Availability status\n"
            "- Per-night room rate\n"
            "- Total stay cost\n"
            "- Final recommendation highlighting best-value and premium options"
        ),
        agent=booking_specialist,
    )

    crew = Crew(
        agents=[researcher, booking_specialist],
        tasks=[task1, task2],
        process=Process.sequential,
        verbose=False,
        output_log_file=False,
        step_callback=step_callback,
    )

    result = crew.kickoff()
    return str(result)
