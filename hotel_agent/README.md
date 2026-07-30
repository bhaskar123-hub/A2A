# Hotel Agent — CrewAI + Groq

> **Who is this for?**
> If you are new to AI agents, this README explains everything from scratch — what CrewAI is, how multi-agent crews work, why the code is split the way it is, and how to run it yourself.

---

## What Is This?

This is an **AI-powered hotel booking assistant for Paris**.

You type a question like _"Find hotels in Paris from June 21 to June 25 for 2 guests"_ and the agent:
1. Sends your request to a **Hotel Researcher** who searches for available properties
2. Hands those results to a **Booking Specialist** who checks rooms and calculates prices
3. Returns a complete answer with hotel options, availability, and total costs

No real hotel APIs are involved — the agent works with **mock (fake) data** so you can learn the pattern without any booking credentials.

---

## Key Concepts (Read This First)

### What is CrewAI?
CrewAI is a Python framework for building **multi-agent systems** — programs where multiple AI agents collaborate on a task. Each agent has a specific **role**, **goal**, and set of **tools** it is allowed to use.

Think of it like a small company: instead of one person doing everything, you have specialists. The researcher finds hotels; the specialist checks prices. Each stays in their lane.

### How is This Different from LangGraph (the Flight Agent)?

This is the most important thing to understand when comparing the two agents:

| | Flight Agent (LangGraph) | Hotel Agent (CrewAI) |
|---|---|---|
| **Style** | One agent, free to decide | Two agents, fixed roles |
| **Flow** | ReAct loop — LLM chooses tools in any order | Sequential — Task 1 always before Task 2 |
| **Flexibility** | High — agent can call tools in any sequence | Low — order is hardcoded by design |
| **Best for** | Open-ended queries needing judgment | Structured workflows with predictable steps |

Neither is better — they are different tools for different problems.

### What is the ReAct Pattern? (Used by Flight Agent, NOT this one)
ReAct means the LLM reasons and acts freely in a loop. This hotel agent does NOT use ReAct. Instead, it uses **sequential tasking**: Task 1 runs to completion, then Task 2 receives Task 1's output and runs.

### What is A2A?
**A2A (Agent-to-Agent)** is Google's open protocol for agents to talk to each other over HTTP. This hotel agent can run in two modes:

| Mode | What it does |
|---|---|
| **Standalone** | You chat with it directly from the terminal |
| **A2A Server** | Listens on port 8002; the Travel Agent calls it over HTTP |

The `core/` folder is the brain — it works the same in both modes. The `a2a/` folder is just the HTTP wrapper.

### What is the Keyword Gate?
Before this agent calls the LLM at all, `main.py` checks whether your message contains hotel-related words (like "hotel", "room", "paris", "night", etc.). If it doesn't, the agent replies with a help message immediately — no LLM call, no API cost. This is a simple but effective optimization.

---

## Folder Structure

```
hotel_agent/
│
├── core/                      <- The brain — pure agent logic, no networking
│   ├── database.py            <- Mock hotel data (hotels, rooms, pricing)
│   ├── tools.py               <- 3 tools the agents can call to get data
│   └── agent.py               <- Two CrewAI agents + the crew runner function
│
├── a2a/                       <- The network layer — exposes the brain over HTTP
│   ├── agent_executor.py      <- Translates: HTTP request -> crew -> HTTP response
│   └── server.py              <- Defines what this agent can do + starts the server
│
├── main.py                    <- Entry point for standalone CLI mode
├── requirements.txt           <- Python packages needed
└── README.md                  <- This file
```

> **Golden rule:** `core/` has zero knowledge of networking or A2A. `a2a/` has zero knowledge of hotels. They only connect in `agent_executor.py`.

---

## File-by-File Walkthrough

### `core/database.py` — The Mock Data

Three Python dictionaries pretend to be a database:

| Dictionary | What it stores | Key (how you look things up) |
|---|---|---|
| `HOTELS_DB` | Hotel listings per city | `"paris"` string (city name, lowercase) |
| `ROOM_INVENTORY_DB` | Rooms available per hotel + type | `(hotel_id, room_type)` tuple |
| `ROOM_PRICING_DB` | Per-night rate + taxes + fees | `(hotel_id, room_type)` tuple |

Example: `HOTELS_DB["paris"]` returns a list of 3 hotel dicts.

---

### `core/tools.py` — The 3 Tools

Tools are ordinary Python functions decorated with `@tool`. The decorator registers them with CrewAI so agents can call them. Each agent only has access to the tools it was given — the Researcher cannot call pricing tools, and the Specialist cannot call search tools.

```
search_hotels           ->  used by Hotel Researcher      ->  searches HOTELS_DB
check_room_availability ->  used by Booking Specialist    ->  searches ROOM_INVENTORY_DB
get_room_pricing        ->  used by Booking Specialist    ->  searches ROOM_PRICING_DB
```

> **Why are `nights` and `guests` typed as `str` instead of `int`?**
> Groq's LLM sometimes sends numbers as strings (e.g., `"4"` instead of `4`). Declaring them as `str` avoids a type mismatch error. The function converts with `int(nights)` internally.

---

### `core/agent.py` — The Two Agents and Crew

This file does three things:

**1. Monkey-patches LiteLLM** (first thing in the file):
CrewAI 1.14.6 has a bug — it injects an `Anthropic-only` field called `cache_breakpoint` into every LLM call, including Groq calls that don't support it. The patch strips that field before every call, silently fixing the bug.

**2. Builds two CrewAI agents** (`build_hotel_agents`):
```
Hotel Researcher        — tools: [search_hotels]
Booking Specialist      — tools: [check_room_availability, get_room_pricing]
```
Agents are built once at startup and reused across all requests.

**3. Runs the crew** (`run_hotel_crew`):
Tasks are created fresh per request because their descriptions embed the user's input text. The Crew runs them in strict sequence (`Process.sequential`):
- Task 1 → Researcher searches hotels
- Task 2 → Specialist receives Task 1's output, checks rooms and prices

---

### `a2a/agent_executor.py` — The Bridge

When the Travel Agent sends an HTTP request, this file:
1. Unpacks the text from the A2A protocol envelope
2. Runs the keyword gate (same check as `main.py`)
3. Calls the CrewAI crew using `asyncio.to_thread()` — because `crew.kickoff()` is synchronous but the A2A server runs in an async event loop

```
HTTP Request (A2A format)
        |
HotelAgentExecutor.execute()
        |
asyncio.to_thread(run_hotel_crew, ...)  <- runs in a background thread
        |
HTTP Response (A2A artifact)
```

> **Why `asyncio.to_thread()`?**
> The A2A server (uvicorn) runs on Python's async event loop. If you call a long-running synchronous function directly inside an async function, it blocks the entire event loop — no other requests can be handled. `to_thread()` offloads the blocking call to a separate thread, keeping the event loop free.

---

### `a2a/server.py` — The HTTP Server

This file MUST set CrewAI's environment variables at the very top — **before** crewai is imported — because CrewAI reads those variables at import time, not at runtime:
```python
os.environ["CREWAI_TELEMETRY_OPT_OUT"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
```

Then it:
- Defines the **Agent Card** — a JSON document the Travel Agent fetches at startup to learn what this agent can do
- Wires up two HTTP endpoints (discovery + task)
- Starts uvicorn on port 8002

---

### `main.py` — Standalone CLI

Adds a **keyword gate** before calling any LLM — if your message contains no hotel-related words, it prints a help message and skips the crew entirely. This saves API calls and speeds up responses to off-topic inputs.

Also defines a `_on_step` callback that is passed to the crew. Every time an agent calls a tool, this callback fires and prints the tool name and input to the terminal.

---

## Available Mock Data

The agent only knows about Paris hotels. Ask about any other city and it will say "No hotels found."

### Hotels

| Hotel ID | Name | Stars | Area | Room Types |
|---|---|---|---|---|
| HTL001 | Hotel Le Marais | 4 | Le Marais | standard, deluxe, suite |
| HTL002 | Budget Inn Paris | 2 | Montparnasse | standard |
| HTL003 | Grand Paris Palace | 5 | Champs-Elysees | deluxe, suite, penthouse |

### Room Inventory

| Hotel | Standard | Deluxe | Suite | Penthouse |
|---|---|---|---|---|
| HTL001 | 5 rooms | 2 rooms | **SOLD OUT** | — |
| HTL002 | 11 rooms | — | — | — |
| HTL003 | — | 3 rooms | 1 room | 1 room |

> HTL001 suite is intentionally sold out — great for testing the "unavailable" path!

### Pricing (per night, per room)

| Hotel | Room Type | Per Night | Taxes (per night) | Fees (flat) |
|---|---|---|---|---|
| HTL001 | Standard | $180 | $27 | $15 |
| HTL001 | Deluxe | $280 | $42 | $20 |
| HTL001 | Suite | $480 | $72 | $30 |
| HTL002 | Standard | $95 | $14 | $10 |
| HTL003 | Deluxe | $420 | $63 | $25 |
| HTL003 | Suite | $750 | $113 | $40 |
| HTL003 | Penthouse | $1800 | $270 | $90 |

---

## Setup

Run all commands from the root `A2A/` folder.

**Step 1 — Create a virtual environment**
```bash
python -m venv hotel_agent/hvenv
```

**Step 2 — Activate it**
```bash
# Windows
hotel_agent\hvenv\Scripts\activate

# Mac / Linux
source hotel_agent/hvenv/bin/activate
```

**Step 3 — Install dependencies**
```bash
pip install -r hotel_agent/requirements.txt
```

**Step 4 — Add your Groq API key**

Create a file called `.env` in the root `A2A/` folder:
```
GROQ_API_KEY=your_groq_api_key_here
```

Get a free key at [console.groq.com](https://console.groq.com).

---

## How to Run

### Mode 1 — Standalone CLI (recommended for learning)

```bash
python -m hotel_agent.main
```

You will see:
```
=======================================================
   Hotel Booking Agent (Standalone - CrewAI)
=======================================================
Type your request below. Type 'exit' to quit.

Example: Find hotels in Paris from 2025-06-21 to 2025-06-25 for 2 guests

You:
```

Type a question and press Enter. Type `exit` to quit.

---

### Mode 2 — A2A Server (used by the Travel Agent)

```bash
python -m hotel_agent.a2a.server
```

The server starts on `http://localhost:8002`.

| Endpoint | Method | Purpose |
|---|---|---|
| `/.well-known/agent-card.json` | GET | Returns this agent's capabilities (discovery) |
| `/` | POST | Receives tasks from the Travel Agent |

---

## Try These 3 Queries

Each query below is designed to highlight a specific tool. Paste them into the standalone CLI one at a time.

---

### Query 1 — Search Hotels (`search_hotels` tool)

> **"Find hotels in Paris from 2025-06-21 to 2025-06-25 for 2 guests"**

**What the agent does:**
- Task 1: Hotel Researcher calls `search_hotels(city="paris", check_in="2025-06-21", check_out="2025-06-25", guests="2")`
- Returns all 3 Paris hotels with their IDs, star ratings, areas, and room types



**Expected answer (summarized):**
```
Found 3 hotel(s) in Paris:
  HTL001 | Hotel Le Marais (4 stars) — Le Marais — standard, deluxe, suite
  HTL002 | Budget Inn Paris (2 stars) — Montparnasse — standard
  HTL003 | Grand Paris Palace (5 stars) — Champs-Elysees — deluxe, suite, penthouse
```

---

### Query 2 — Check Room Availability (`check_room_availability` tool)

> **"Is a deluxe room available at Hotel Le Marais in Paris for 2025-06-21 to 2025-06-23?"**

**What the agent does:**
- Task 1: Researcher finds HTL001 via `search_hotels`
- Task 2: Specialist calls `check_room_availability(hotel_id="HTL001", room_type="deluxe")`
- Returns how many rooms are left (or SOLD OUT)



**Expected answer (summarized):**
```
HTL001 | Deluxe room: AVAILABLE - 2 room(s) remaining.
```

*Bonus: ask about the **suite** at HTL001 — it is intentionally sold out!*

---

### Query 3 — Full Pricing Breakdown (`get_room_pricing` tool)

> **"How much would a 4-night standard room stay at Budget Inn Paris cost for 1 guest?"**

**What the agent does:**
- Task 1: Researcher locates HTL002 via `search_hotels`
- Task 2: Specialist calls `check_room_availability("HTL002", "standard")` then `get_room_pricing("HTL002", "standard", nights="4", guests="1")`
- Multiplies per-night rate by 4 nights, adds flat fees



**Expected answer (summarized):**
```
Price for 4 night(s) at HTL002 (Standard) for 1 guest:
  Per Night  : $95
  Subtotal   : $380 (4 nights)
  Taxes      : $56
  Fees       : $10
  Total      : $446 USD
```

---

### Bonus — All 3 Tools in One Query

> **"Find the best hotel in Paris from 2025-06-21 to 2025-06-25 for 2 guests. Check what rooms are available and give me a full price breakdown for a 4-night stay."**

The Crew will automatically chain all three tools:
`search_hotels` → `check_room_availability` (x multiple hotels) → `get_room_pricing` (x available rooms)

---

## How the Sequential Crew Works — Step by Step

Here is exactly what happens inside the crew when you send the bonus query:

```
You: "Find hotels in Paris from 2025-06-21 to 2025-06-25 for 2 guests..."
                        |
                        v
         Keyword gate: "paris", "hotel", "guests" found -> pass
                        |
                        v
              Crew starts (Process.sequential)
                        |
              +---------+----------+
              |    TASK 1          |
              |  Hotel Researcher  |
              |  Goal: find hotels |
              +---------+----------+
                        |
              Tool call: search_hotels("paris", "2025-06-21", "2025-06-25", "2")
              Result:    3 hotels returned (HTL001, HTL002, HTL003)
                        |
              Task 1 output written
                        |
              +---------+----------+
              |    TASK 2          |
              | Booking Specialist |
              | Receives Task 1    |
              | output as context  |
              +---------+----------+
                        |
              Tool call: check_room_availability("HTL001", "standard")
              Result:    AVAILABLE — 5 rooms remaining
                        |
              Tool call: get_room_pricing("HTL001", "standard", "4", "2")
              Result:    $180/night, total $762 for 4 nights
                        |
              Tool call: check_room_availability("HTL002", "standard")
              Result:    AVAILABLE — 11 rooms remaining
                        |
              Tool call: get_room_pricing("HTL002", "standard", "4", "2")
              Result:    $95/night, total $446 for 4 nights
                        |
              ... (continues for more hotels/rooms)
                        |
              Task 2 output written
                        |
                        v
Agent: "Here are your Paris hotel options:
        Best Value: Budget Inn Paris (HTL002) — $446 total for 4 nights...
        Mid-range:  Hotel Le Marais (HTL001)  — $762 total for 4 nights...
        Premium:    Grand Paris Palace (HTL003) ..."
```

---

## Known CrewAI Bugs (and How They Are Fixed)

CrewAI 1.14.6 has several bugs that affect this project. These are already fixed in the code, but understanding them helps you debug similar issues.

### Bug 1 — `cache_breakpoint` Rejected by Groq

**What happens:** CrewAI injects an `Anthropic-only` field called `cache_breakpoint` into every LLM message, including calls to Groq which does not support this field. Groq rejects the call with an error.

**Fix:** `core/agent.py` monkey-patches `litellm.completion` to strip that field from every message before the call goes out. This runs at import time and is invisible to the rest of the code.

```python
# Simplified version of the fix:
original = litellm.completion
def patched(*args, **kwargs):
    for msg in kwargs.get("messages", []):
        msg.pop("cache_breakpoint", None)    # strip the bad field
    return original(*args, **kwargs)
litellm.completion = patched
```

---

### Bug 2 — Windows Encoding Crash

**What happens:** CrewAI's verbose logging tries to print Unicode characters (like emojis or special symbols). Windows terminals use cp1252 encoding by default, which cannot display those characters. This causes a `UnicodeEncodeError` that crashes the crew run.

**Fix:** All agents and the Crew are created with `verbose=False`. Tool output strings use only standard ASCII characters.

---

### Bug 3 — Telemetry Timeout on Every Run

**What happens:** CrewAI tries to send usage telemetry to an external server on every run. This causes a 5–10 second delay at startup (or longer if the network request times out).

**Fix:** `os.environ["CREWAI_TELEMETRY_OPT_OUT"] = "true"` and `os.environ["OTEL_SDK_DISABLED"] = "true"` are set **before** importing crewai in `main.py` and `a2a/server.py`. Setting them in `.env` is too late — CrewAI reads these values at import time.

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `GROQ_API_KEY not found` | `.env` missing or in wrong folder | Create `.env` in the root `A2A/` folder |
| `ModuleNotFoundError` | Wrong venv active or packages not installed | Run `pip install -r hotel_agent/requirements.txt` |
| `No hotels found in ...` | You asked about a city other than Paris | Only `paris` is in the mock data |
| Slow startup (10+ seconds) | CrewAI telemetry not disabled | Ensure `CREWAI_TELEMETRY_OPT_OUT=true` is set before crewai imports |
| `UnicodeEncodeError` | `verbose=True` on Windows | Keep `verbose=False` on all agents and the Crew |
| `cache_breakpoint` error | Monkey-patch not applied | Ensure `core/agent.py` is imported before any crew runs |

---

## Dependencies

| Package | Why it's needed |
|---|---|
| `crewai` | Multi-agent framework — Agent, Task, Crew, Process |
| `litellm` | LLM abstraction layer used internally by CrewAI |
| `python-dotenv` | Loads `GROQ_API_KEY` from the `.env` file |
| `a2a-sdk[http-server]` | A2A protocol client + server utilities |
| `uvicorn` | ASGI server that runs the Starlette web app |
