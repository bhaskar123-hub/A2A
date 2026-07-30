# Travel Agent — Google ADK + A2A Orchestrator

> **Who is this for?**
> If you are new to AI agents, this README explains everything from scratch — what an orchestrator is, how Google ADK works, how the Travel Agent discovers and delegates to other agents, and how to run the full system.

---

## What Is This?

This is the **central brain of the entire A2A demo** — a Travel Agent that coordinates the Flight Agent and Hotel Agent.

The important thing to understand: **the Travel Agent does not know anything about flights or hotels itself.** It knows only one thing — it has two specialist helpers it can call. When you ask it a question, it figures out which helper(s) to call, sends your request, waits for the answer, and presents it to you.

This pattern is called an **orchestrator**.

```
You  ──────────────────────────────────────────────────────►  Travel Agent
                                                                    │
                              ┌──────────────────────────────────── │ ────────────────────────────────────┐
                              │                                      │                                     │
                              ▼                                      ▼                                     │
                    call_flight_agent()                    call_hotel_agent()                              │
                              │                                      │                                     │
                              ▼                                      ▼                                     │
              Flight Agent (port 8001)                  Hotel Agent (port 8002)                           │
              [LangGraph ReAct]                         [CrewAI Sequential]                               │
                              │                                      │                                     │
                              └──────────────► combine ◄────────────┘                                     │
                                                  │                                                       │
                                                  └───────────────────────────────────────────────────────►
                                                           Final answer to you
```

---

## Key Concepts (Read This First)

### What is an Orchestrator?
An orchestrator is an agent that **delegates work to other agents** instead of doing it itself. It is like a travel agency manager who doesn't search for flights or hotels personally — they call a flight specialist and a hotel specialist and combine what they hear.

The Travel Agent is that manager.

### What is Google ADK?
**ADK (Agent Development Kit)** is Google's Python framework for building LLM agents. It provides:

| Component | What it does |
|---|---|
| `LlmAgent` | An agent that uses an LLM to decide which tools to call |
| `Runner` | Drives the agent loop: receives a message, runs the LLM, handles tool calls, returns a response |
| `InMemorySessionService` | Stores conversation history so the agent remembers earlier messages |

### What is Dynamic Discovery?
Most demos hardcode what sub-agents can do in the system prompt:
```
# Bad (hardcoded):
"The flight agent can search for flights between airports."
```

This Travel Agent reads the **Agent Cards** from the Flight and Hotel servers at startup and injects their real skill descriptions into the system prompt automatically:
```
# Good (dynamic):
"Search Flights: Find available flights between two airports on a given date.
 Checks seat availability and returns full price breakdowns..."
```

If a sub-agent updates its skill description, the Travel Agent picks it up on next startup — no code change needed.

### What is an Agent Card?
An Agent Card is a JSON document that every A2A server publishes at:
```
GET /.well-known/agent-card.json
```

It answers: *"Who am I, what can I do, and how do you talk to me?"* The Travel Agent fetches these cards from both servers to learn their capabilities before the first user message arrives.

### What is A2A (Agent-to-Agent)?
**A2A** is Google's open protocol for agents talking to each other over HTTP. When the Travel Agent calls `call_flight_agent("Find flights from JFK to CDG")`, it:
1. Opens an HTTP connection to `http://localhost:8001`
2. Sends a JSON-RPC task with the user's question
3. Waits for the Flight Agent to process it
4. Gets the answer back as an artifact

This is the A2A protocol in action — the Travel Agent is the **client**, the Flight/Hotel Agents are the **servers**.

---

## Folder Structure

```
travel_agent/
│
├── core/                      <- The brain — pure agent logic
│   ├── discovery.py           <- Component 1: Fetch Agent Cards at startup
│   ├── tools.py               <- Component 2: Send A2A tasks to sub-agents
│   └── builder.py             <- Component 3: Build the ADK agent with dynamic prompt
│
├── agent.py                   <- ADK web entry point  (adk web command)
├── main.py                    <- CLI entry point      (python -m travel_agent.main)
├── requirements.txt           <- Python packages needed
└── README.md                  <- This file
```

> **Notice:** There is no `a2a/` folder here. The Travel Agent is a **client** that calls other agents over A2A — it does not expose itself as an A2A server.

---

## File-by-File Walkthrough

### `core/discovery.py` — Component 1: Agent Discovery

Fetches Agent Cards from both servers at startup and returns a structured dict:

```python
{
    "flight": {
        "url":    "http://localhost:8001",
        "name":   "Flight Agent",
        "skills": "Search Flights: Find available flights between two airports..."
    },
    "hotel": {
        "url":    "http://localhost:8002",
        "name":   "Hotel Agent",
        "skills": "Search Hotels: Find available hotels in a city..."
    }
}
```

This dict is passed to `builder.py` to construct the system prompt.

Uses `A2ACardResolver` from `a2a-sdk` — a helper that handles the HTTP GET and parses the JSON response into a typed `AgentCard` object.

---

### `core/tools.py` — Component 2: A2A Client Tools

Two plain Python async functions that the ADK agent can call as tools:

```
call_flight_agent(query)  ->  sends query to Flight Agent via A2A -> returns answer
call_hotel_agent(query)   ->  sends query to Hotel Agent  via A2A -> returns answer
```

**Why plain functions (no `@tool` decorator)?**
Google ADK automatically treats any plain Python function added to `tools=[...]` as a tool. The LLM reads the function's **docstring** to decide when to call it — no decorator needed.

**The A2A call inside `_send_task()`:**
```
create_client(server_url)          -> opens connection, fetches Agent Card
new_text_message(query)            -> wraps plain text in A2A message format
client.send_message(request)       -> sends the task over HTTP (JSON-RPC)
response.task.artifacts[0].parts[0].text  -> digs out the answer text
client.close()                     -> cleans up the connection
```

The response is an async iterator even for non-streaming calls — the SDK always returns one. We use `async for` and `break` as soon as we have the first complete response.

---

### `core/builder.py` — Component 3: ADK Agent Builder

Builds the `LlmAgent` with three steps:

1. **Choose the LLM** — passes `"groq/llama-3.3-70b-versatile"` as a plain string. ADK recognizes the `groq/` prefix and routes through LiteLLM automatically.

2. **Build the instruction** — injects the real skill descriptions from the discovered Agent Cards into the system prompt. The LLM uses these to decide which tool to call.

3. **Create the agent** — `LlmAgent(name, model, instruction, tools=[...])`.

> **Why a plain string model instead of `LiteLlm()` object?**
> ADK web serializes the agent to JSON for its graph visualization. `LiteLlm()` objects are not Pydantic-serializable and cause a 500 error. A plain string is serializable — same behavior, no crash.

---

### `agent.py` — ADK Web Entry Point

This file exists **only** for the `adk web` command. ADK web scans for `agent.py` files containing a `root_agent` variable and uses that to serve the chat UI.

**The key constraint:** ADK web is itself a FastAPI/uvicorn server — it already has an event loop running when it imports this file. This means you **cannot** use `asyncio.run()` here.

**The fix:** use synchronous `httpx.get()` instead of async HTTP for discovery at import time. `httpx` supports both sync and async modes — we use sync here.

```python
# agent.py does discovery synchronously at import time
discovered_agents = _discover_sync()     # plain httpx.get() — no event loop needed
root_agent = build_travel_agent(discovered_agents)
```

---

### `main.py` — CLI Entry Point

Runs the full async startup sequence and conversation loop:

```
1. load .env
2. await discover_agents()      <- async HTTP to fetch Agent Cards
3. build_travel_agent()         <- creates the ADK agent
4. Runner + InMemorySessionService  <- ADK plumbing
5. session = create_session()   <- one session keeps chat history
6. while True: input -> Runner -> print response
```

ADK fires many events during a run (one for each LLM step, tool call, etc.). We filter with `event.is_final_response()` to only print the final answer.

Everything here is `async` because:
- `runner.run_async()` is an async generator
- `call_flight_agent` / `call_hotel_agent` use async HTTP (httpx)

---

## How the Full System Works — End to End

```
Startup:
  Travel Agent starts
      -> fetches flight card from localhost:8001
      -> fetches hotel card  from localhost:8002
      -> builds system prompt with real skill descriptions
      -> ready for user input

User types: "Find flights from JFK to CDG on 2025-06-20 and hotels in Paris"
      |
      v
ADK Runner feeds message to LlmAgent
      |
      v
LLM reads instruction + tool docstrings
      -> "This needs both flight and hotel info"
      -> "I'll call both tools"
      |
      ├─────────────────────────────────────────────────────────────┐
      v                                                             v
call_flight_agent(                                    call_hotel_agent(
  "Find flights from JFK to CDG on 2025-06-20"  )     "Find hotels in Paris" )
      |                                                             |
      v                                                             v
A2A task -> POST http://localhost:8001/           A2A task -> POST http://localhost:8002/
      |                                                             |
      v                                                             v
Flight Agent runs LangGraph ReAct loop            Hotel Agent runs CrewAI Crew
  search_flights -> check_seats -> get_price         search_hotels -> check_rooms -> get_price
      |                                                             |
      v                                                             v
Returns flight results as A2A artifact            Returns hotel results as A2A artifact
      |                                                             |
      └──────────────────────► LLM combines ◄──────────────────────┘
                                    |
                                    v
Agent: "Here are your options:
        FLIGHTS: AF1234 (Air France) departs 10:30, economy $470 total...
        HOTELS:  Hotel Le Marais (4 stars), standard room $762 for 4 nights..."
```

---

## Prerequisites — Start in This Order

**Both sub-agents must be running before the Travel Agent starts.** The Travel Agent fetches their Agent Cards at startup — if a server is down, it raises a clear error.

**Terminal 1 — Flight Agent (port 8001)**
```bash
# From the root A2A/ folder
flight_agent\fvenv\Scripts\activate
python -m flight_agent.a2a.server
```

**Terminal 2 — Hotel Agent (port 8002)**
```bash
hotel_agent\hvenv\Scripts\activate
python -m hotel_agent.a2a.server
```

**Terminal 3 — Travel Agent**
```bash
travel_agent\tvenv\Scripts\activate
python -m travel_agent.main
```

You should see:
```
Discovering agents...
  Found: Flight Agent  (http://localhost:8001)
  Found: Hotel Agent   (http://localhost:8002)
Discovery complete.

=======================================================
   Travel Agent  (Google ADK + A2A)
=======================================================
Agents available:
  - Flight Agent  (http://localhost:8001)
  - Hotel Agent   (http://localhost:8002)

Type your travel request below. Type 'exit' to quit.
```

---

## Setup

Run all commands from the root `A2A/` folder.

**Step 1 — Create a virtual environment**
```bash
python -m venv travel_agent/tvenv
```

**Step 2 — Activate it**
```bash
# Windows
travel_agent\tvenv\Scripts\activate

# Mac / Linux
source travel_agent/tvenv/bin/activate
```

**Step 3 — Install dependencies**
```bash
pip install -r travel_agent/requirements.txt
```

**Step 4 — Add your Groq API key**

Create a `.env` file in the root `A2A/` folder:
```
GROQ_API_KEY=your_groq_api_key_here
```

---

## How to Run

### Mode 1 — CLI (Terminal chat)

```bash
python -m travel_agent.main
```

Best for: learning, debugging, seeing raw output.

---

### Mode 2 — ADK Web (Browser chat UI)

```bash
# Must be run from inside the travel_agent/ folder
cd travel_agent
adk web
```

Then open `http://localhost:8000` in your browser and select `travel_agent`.

Best for: demonstrating the agent visually, using the built-in chat interface.

> **Important:** Run `adk web` from inside the `travel_agent/` folder, not from `A2A/`. ADK web needs to find `agent.py` in the current directory.

---

## Try These Queries

### Query 1 — Flight only (`call_flight_agent` used)

> **"Find economy flights from JFK to Paris on 2025-06-20"**

The LLM sees a flight request → calls `call_flight_agent` only → Flight Agent runs its LangGraph ReAct loop → returns flight options.

**What you will see:**
```
[Travel Agent thinking...]

Agent: Here are the available economy flights from JFK to Paris (CDG) on 2025-06-20:

  AF1234 | Air France — departs 10:30, arrives 00:05+1 | 7h35m non-stop
  Economy: 14 seats available | Total: $470 USD

  DL4521 | Delta Airlines — departs 18:00, arrives 08:30+1 | 8h30m non-stop
  Economy: 27 seats available | Total: $423 USD
  ...
```

---

### Query 2 — Hotel only (`call_hotel_agent` used)

> **"Find hotels in Paris from 2025-06-21 to 2025-06-25 for 2 guests"**

The LLM sees a hotel request → calls `call_hotel_agent` only → Hotel Agent runs its CrewAI Crew → returns hotel options with pricing.

**What you will see:**
```
[Travel Agent thinking...]

Agent: Here are the available hotels in Paris for your stay (June 21-25, 2 guests):

  HTL001 | Hotel Le Marais (4 stars) — Le Marais
  Standard room: AVAILABLE | 4 nights total: $762 USD

  HTL002 | Budget Inn Paris (2 stars) — Montparnasse
  Standard room: AVAILABLE | 4 nights total: $446 USD
  ...
```

---

### Query 3 — Both agents called simultaneously

> **"I'm flying from JFK to Paris on 2025-06-20 and need hotels from June 21 to June 25 for 2 guests. Show me options for both."**

The LLM sees both flight AND hotel in one request → calls **both** `call_flight_agent` and `call_hotel_agent` → waits for both responses → combines them into one answer.

This is the core A2A demo — a single conversational message triggers two agents running independently, with results merged by the orchestrator.

**What you will see:**
```
[Travel Agent thinking...]

Agent: Here is your complete trip plan for Paris:

FLIGHTS (JFK to CDG, June 20):
  Best option: DL4521 | Delta Airlines | $423 USD economy
  ...

HOTELS (Paris, June 21-25, 2 guests):
  Best value: Budget Inn Paris | $446 USD for 4 nights
  Mid-range:  Hotel Le Marais | $762 USD for 4 nights
  ...
```

---

## Dependencies

| Package | Why it's needed |
|---|---|
| `google-adk` | ADK framework — `LlmAgent`, `Runner`, `InMemorySessionService` |
| `litellm` | Lets ADK talk to Groq (and other non-Google LLMs) |
| `a2a-sdk` | A2A protocol client — `create_client`, `A2ACardResolver`, `send_message` |
| `httpx` | Async and sync HTTP client — used by discovery and A2A client |
| `python-dotenv` | Loads `GROQ_API_KEY` from the `.env` file |

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `Could not reach Flight Agent` | Flight server not running | Start `python -m flight_agent.a2a.server` first |
| `Could not reach Hotel Agent` | Hotel server not running | Start `python -m hotel_agent.a2a.server` first |
| `GROQ_API_KEY not found` | `.env` missing or wrong folder | Create `.env` in the root `A2A/` folder |
| `RuntimeError: asyncio.run() cannot be called` | Running `adk web` and something used `asyncio.run()` at import | `agent.py` uses sync `httpx.get()` — ensure you haven't changed that |
| `PydanticSerializationError` on `adk web` | Model set as `LiteLlm()` object | Keep model as plain string `"groq/llama-3.3-70b-versatile"` in `builder.py` |
| `no compatible transports found` | Sub-agent's `AgentInterface` missing `protocol_binding` | Check `protocol_binding="JSONRPC"` is set in each sub-agent's `server.py` |
| `ModuleNotFoundError` | Wrong venv active | Activate `travel_agent\tvenv` |

---

## How This Differs from the Sub-Agents

| | Flight Agent | Hotel Agent | Travel Agent |
|---|---|---|---|
| **Framework** | LangGraph | CrewAI | Google ADK |
| **Role** | Worker (A2A server) | Worker (A2A server) | Orchestrator (A2A client) |
| **Talks to users?** | Only in standalone mode | Only in standalone mode | Always |
| **Has tools?** | Yes — 3 flight tools | Yes — 3 hotel tools | Yes — 2 tools that call other agents |
| **Knows about bookings?** | Yes — flight data | Yes — hotel data | No — delegates everything |
| **Port** | 8001 | 8002 | None (client only) |
