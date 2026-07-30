# =============================================================================
# COMPONENT 1: Agent Executor
# =============================================================================
# PURPOSE:
#   Bridge between the A2A protocol and the CrewAI hotel crew.
#
#   When the Travel Agent sends a task over HTTP, the A2A server hands it
#   to this class. Our job:
#     1. Unpack the incoming message text from the A2A task
#     2. Run the keyword gate (same as standalone main.py)
#     3. Feed the text into the CrewAI crew
#     4. Report the result back through the A2A event queue
#
# FLOW:
#   Travel Agent (HTTP POST) -> A2A Server -> AgentExecutor.execute() -> CrewAI Crew
# =============================================================================

import os
import asyncio

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.helpers import get_message_text, new_task_from_user_message, new_text_part

# Import path: hotel_agent.core.agent (not the old flat hotel_agent.agent)
from hotel_agent.core.agent import build_hotel_agents, run_hotel_crew

# Keywords that indicate a valid hotel booking request.
# Mirrors the gate in standalone main.py so behaviour is consistent.
BOOKING_KEYWORDS = {
    "hotel", "hotels", "room", "rooms", "book", "booking",
    "stay", "night", "nights", "check-in", "check-out",
    "guest", "guests", "paris", "availability", "price", "find", "search",
}

HELP_TEXT = (
    "I am a Hotel Booking Assistant for Paris hotels. "
    "Try: 'Find hotels in Paris from 2025-06-21 to 2025-06-25 for 2 guests'"
)


def _is_booking_request(text: str) -> bool:
    lowered = text.lower()
    return any(kw in lowered for kw in BOOKING_KEYWORDS)


class HotelAgentExecutor(AgentExecutor):
    """
    Wraps the CrewAI hotel crew so it can be called by the A2A server.

    The two CrewAI agents (researcher + specialist) are built once at startup
    and reused across requests. Tasks are created fresh per request inside
    run_hotel_crew() because their descriptions embed the user input.
    """

    def __init__(self):
        # Build the two CrewAI agents once when the server starts.
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not set in environment")
        self.researcher, self.specialist = build_hotel_agents(api_key)

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """
        Called by the A2A server for every incoming task request.

        context     : holds the incoming A2A message and current task (if any)
        event_queue : we push status updates and the final result into this queue
        """

        # --- Step 1: Register the task ---
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)

        updater = TaskUpdater(event_queue, task.id, task.context_id)

        # --- Step 2: Signal working ---
        # start_work() sets state to TASK_STATE_WORKING — client knows we're busy
        await updater.start_work()

        # --- Step 3: Extract plain text ---
        user_text = get_message_text(context.message)

        if not user_text:
            result_text = "No text input received. Please describe the hotel you need."

        elif not _is_booking_request(user_text):
            # --- Step 4: Keyword gate ---
            # Skip the LLM entirely for non-booking inputs, same as standalone mode.
            result_text = HELP_TEXT

        else:
            # --- Step 5: Run the CrewAI crew ---
            # CrewAI's crew.kickoff() is synchronous. The A2A server runs inside
            # an asyncio event loop (uvicorn), so we can't call sync code directly.
            # asyncio.to_thread() offloads it to a thread pool — the event loop
            # stays free while CrewAI works.
            try:
                result_text = await asyncio.to_thread(
                    run_hotel_crew, self.researcher, self.specialist, user_text
                )
            except Exception as e:
                result_text = f"Hotel search failed: {e}\n\n{HELP_TEXT}"

        # --- Step 6: Attach result as artifact ---
        await updater.add_artifact(
            parts=[new_text_part(result_text)],
            artifact_id="hotel-result",
            name="Hotel Search Result",
        )

        # --- Step 7: Mark complete ---
        # complete() sets TASK_STATE_COMPLETED — client can now read the artifact.
        await updater.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("Cancel is not supported by the Hotel Agent.")
