import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from flight_agent.core.agent import build_flight_agent

load_dotenv()


def run():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not found in .env file")

    agent = build_flight_agent(api_key)

    print("=" * 55)
    print("   Flight Booking Agent (Standalone - LangGraph)")
    print("=" * 55)
    print("Type your request below. Type 'exit' to quit.\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("exit", "quit"):
            break
        if not user_input:
            continue

        print("\n[Agent thinking...]\n")

        final = ""
        for chunk in agent.stream({"messages": [HumanMessage(content=user_input)]}):
            # chunk keys: "agent" (LLM decision) or "tools" (tool result)
            if "agent" in chunk:
                for msg in chunk["agent"]["messages"]:
                    # tool_calls present → LLM decided to call a tool
                    for tc in getattr(msg, "tool_calls", []):
                        args_str = ", ".join(f"{k}={v!r}" for k, v in tc["args"].items())
                        print(f"  [Tool called]  {tc['name']}({args_str})")
            elif "tools" in chunk:
                for msg in chunk["tools"]["messages"]:
                    print(f"  [Tool result]  {msg.name}: {msg.content[:120]}")
                    print()

        # final answer is always the last message in the agent node
        final = chunk["agent"]["messages"][-1].content
        print(f"Agent: {final}\n")
        print("-" * 55)


if __name__ == "__main__":
    run()
