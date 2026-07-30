# =============================================================================
# COMPONENT 1: Agent Executor
# =============================================================================
# PURPOSE:
#   This is the BRIDGE between the A2A protocol and your existing LangGraph agent.
#
#   When the Travel Agent (client) sends a task over HTTP, the A2A server
#   receives it and hands it to this class. Our job here is to:
#     1. Unpack the incoming message text from the A2A task
#     2. Feed that text into the LangGraph flight agent
#     3. Report the result back through the A2A event queue
#
# FLOW:
#   Travel Agent (HTTP POST) -> A2A Server -> AgentExecutor.execute() -> LangGraph Agent
# =============================================================================

import os
from langchain_core.messages import HumanMessage

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.helpers import get_message_text, new_task_from_user_message, new_text_part

# Import path updated: flight_agent.agent -> flight_agent.core.agent
from flight_agent.core.agent import build_flight_agent


class FlightAgentExecutor(AgentExecutor):
    """
    Wraps the LangGraph flight agent so it can be called by the A2A server.

    The A2A server calls execute() each time a new task arrives from a client.
    We translate: A2A protocol objects -> LangGraph invocation -> A2A protocol objects.
    """

    def __init__(self):
        # Build the LangGraph agent once when the server starts.
        # It will be reused for every incoming request (stateless per request).
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not set in environment")
        self.agent = build_flight_agent(api_key)

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """
        Called by the A2A server for every incoming task request.

        context     : holds the incoming A2A message and current task (if any)
        event_queue : we push status updates and the final result into this queue;
                      the server streams them back to the client
        """

        # --- Step 1: Register the task ---
        # If the client is continuing an existing task, reuse it.
        # Otherwise create a fresh task object from the incoming message.
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)

        # TaskUpdater is a helper that sends structured status events into the queue
        updater = TaskUpdater(event_queue, task.id, task.context_id)

        # --- Step 2: Signal that we are working ---
        # start_work() sets state to TASK_STATE_WORKING — client knows we're busy
        await updater.start_work()

        # --- Step 3: Extract plain text from the A2A message ---
        # A2A messages can carry multiple content parts (text, files, data).
        # get_message_text() pulls out just the text portion.
        user_text = get_message_text(context.message)

        if not user_text:
            result_text = "No text input received. Please describe the flight you need."
        else:
            # --- Step 4: Call the LangGraph ReAct agent ---
            # Identical to standalone main.py — wrap in HumanMessage, invoke, grab last message
            response = self.agent.invoke(
                {"messages": [HumanMessage(content=user_text)]}
            )
            result_text = response["messages"][-1].content

        # --- Step 5: Attach the result as an artifact ---
        # Artifacts are the "outputs" of a task (text, files, structured data).
        # The client reads these to get the actual answer.
        await updater.add_artifact(
            parts=[new_text_part(result_text)],
            artifact_id="flight-result",
            name="Flight Search Result",
        )

        # --- Step 6: Mark the task complete ---
        # complete() sets TASK_STATE_COMPLETED — client can now read the artifact.
        await updater.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("Cancel is not supported by the Flight Agent.")
