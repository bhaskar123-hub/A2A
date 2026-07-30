# Flight Agent — LangGraph + Groq

> **Who is this for?**
> If you are new to AI agents, this README explains everything from scratch — what an agent is, how it thinks, why the folders are split the way they are, and how to run it yourself.

---

## What Is This?

This is an **AI-powered flight booking assistant**.

You type a question like _"Find me a flight from JFK to Paris on June 20"_ and the agent:
1. Understands your intent using an LLM (Large Language Model)
2. Decides which tool(s) to call to get real data
3. Calls those tools, reads the results
4. Replies in plain English with flights, seat availability, and pricing

No real airline APIs are involved — the agent works with **mock (fake) data** so you can learn the pattern without needing API keys for airlines.

---

## Key Concepts (Read This First)

### What is an LLM?
A Large Language Model (like GPT or Llama) is a neural network trained on vast amounts of text. It can read your question and generate a smart reply. This agent uses **Llama 3.3 70B** running on **Groq** (a fast inference platform).

### What is LangGraph?
LangGraph is a Python library from LangChain for building **stateful agent workflows**. Think of it as a way to wire up "the LLM calls a tool → tool returns data → LLM decides what to do next" loop cleanly.

### What is the ReAct Pattern?
**ReAct = Reason + Act**. Instead of the LLM answering from memory, it follows this loop:

```
LLM reads your question
    → LLM thinks: "I need to search for flights first"
    → LLM calls search_flights tool
    → Tool returns data
    → LLM thinks: "Now I should check seat availability"
    → LLM calls check_seat_availability tool
    → Tool returns data
    → LLM thinks: "I have enough — I'll reply now"
    → LLM writes your answer
```

This is exactly how this agent works under the hood.

### What is A2A?
**A2A (Agent-to-Agent)** is Google's open protocol for agents to talk to each other over HTTP. This flight agent can run in two modes:

| Mode | What it does |
|---|---|
| **Standalone** | You chat with it directly from the terminal |
| **A2A Server** | It listens on port 8001 and another agent (the Travel Agent) calls it over HTTP |

The `core/` folder is the brain — it works the same in both modes. The `a2a/` folder is just the HTTP wrapper.

---

## Folder Structure

```
flight_agent/
│
├── core/                      ← The brain — pure agent logic, no networking
│   ├── database.py            ← Mock flight data (flights, seats, prices)
│   ├── tools.py               ← 3 functions the LLM can call to get data
│   └── agent.py               ← Wires the LLM + tools into a ReAct agent
│
├── a2a/                       ← The network layer — exposes the brain over HTTP
│   ├── agent_executor.py      ← Translates: HTTP request → agent → HTTP response
│   └── server.py              ← Defines what this agent can do + starts the server
│
├── main.py                    ← Entry point for standalone CLI mode
├── requirements.txt           ← Python packages needed
└── README.md                  ← This file
```

> **Golden rule:** `core/` has zero knowledge of networking or A2A. `a2a/` has zero knowledge of flights. They only connect in `agent_executor.py`.

---

## File-by-File Walkthrough

### `core/database.py` — The Mock Data

Three Python dictionaries pretend to be a database:

| Dictionary | What it stores | Key (how you look things up) |
|---|---|---|
| `FLIGHTS_DB` | Flight schedules | `(origin, destination, date)` tuple |
| `SEAT_INVENTORY_DB` | Seats available per cabin | `(flight_id, cabin_class)` tuple |
| `PRICING_DB` | Fare + taxes + fees | `(flight_id, cabin_class)` tuple |

Example: `FLIGHTS_DB[("JFK", "CDG", "2025-06-20")]` returns a list of 3 flights.

---

### `core/tools.py` — The 3 Tools

Tools are ordinary Python functions decorated with `@tool`. The decorator tells LangGraph "the LLM is allowed to call this function". The LLM reads the **docstring** to understand what the tool does and what arguments it needs.

```
search_flights          →  searches FLIGHTS_DB
check_seat_availability →  searches SEAT_INVENTORY_DB
get_price_breakdown     →  searches PRICING_DB, multiplies by passenger count
```

> **Why are some arguments typed as `str` instead of `int`?**
> Groq's LLM sometimes sends numbers as strings (e.g., `"2"` instead of `2`). Declaring `passengers: str = "1"` avoids a type mismatch error. The function converts it with `int(passengers)` internally.

---

### `core/agent.py` — The ReAct Agent

This file does two things:
1. Creates a **Groq LLM** client (Llama 3.3 70B, temperature 0 = deterministic answers)
2. Calls `create_react_agent(model, tools, prompt)` from LangGraph to build the agent

The **system prompt** tells the LLM its role and the order to call tools:
```
1. search_flights      → find options
2. check_seat_availability → confirm seats exist
3. get_price_breakdown → show the cost
```

---

### `a2a/agent_executor.py` — The Bridge

When the Travel Agent sends an HTTP request, this file:
1. Unpacks the text from the A2A protocol envelope
2. Feeds it to the LangGraph agent (same call as `main.py`)
3. Wraps the result back into A2A format and sends it as an HTTP response

```
HTTP Request (A2A format)
        ↓
FlightAgentExecutor.execute()
        ↓
self.agent.invoke({"messages": [HumanMessage(content=user_text)]})
        ↓
HTTP Response (A2A artifact)
```

---

### `a2a/server.py` — The HTTP Server

This file:
- **Agent Card** — a JSON document advertising what this agent can do. The Travel Agent fetches this at `GET /.well-known/agent-card.json` to learn about this agent's capabilities.
- **Routes** — two endpoints: the card endpoint (GET) and the task endpoint (POST /)
- **Startup** — launches a uvicorn ASGI server on port 8001

---

### `main.py` — Standalone CLI

A simple while loop: read user input → invoke agent → print response. No networking involved.

---

## Available Mock Data

The agent only knows about these flights. Ask about anything else and it will say "No flights found."

### Routes

| From | To | Date |
|---|---|---|
| JFK (New York) | CDG (Paris) | 2025-06-20 |
| LAX (Los Angeles) | CDG (Paris) | 2025-06-20 |

### Flights

| Flight ID | Airline | Route | Departure | Duration | Stops | Cabins |
|---|---|---|---|---|---|---|
| AF1234 | Air France | JFK → CDG | 10:30 | 7h35m | 0 | Economy, Business, First |
| DL4521 | Delta Airlines | JFK → CDG | 18:00 | 8h30m | 0 | Economy, Business |
| BA0117 | British Airways | JFK → CDG | 22:15 | 9h30m | 1 | Economy only |
| AF0065 | Air France | LAX → CDG | 15:00 | 11h30m | 0 | Economy, Business, First |

### Seat Inventory

| Flight | Economy | Business | First |
|---|---|---|---|
| AF1234 | 14 seats | 3 seats | **SOLD OUT** |
| DL4521 | 27 seats | 6 seats | — |
| BA0117 | 52 seats | — | — |
| AF0065 | 19 seats | 4 seats | 2 seats |

### Pricing (per passenger)

| Flight | Economy | Business | First |
|---|---|---|---|
| AF1234 | $380 + $72 + $18 | $920 + $145 + $35 | $2100 + $310 + $90 |
| DL4521 | $340 + $65 + $18 | $870 + $130 + $35 | — |
| BA0117 | $290 + $58 + $18 | — | — |
| AF0065 | $420 + $80 + $18 | $1050 + $160 + $35 | $2400 + $350 + $90 |

*(Format: base fare + taxes + fees)*

---

## Setup

Run all commands from the root `A2A/` folder.

**Step 1 — Create a virtual environment**
```bash
python -m venv flight_agent/fvenv
```

**Step 2 — Activate it**
```bash
# Windows
flight_agent\fvenv\Scripts\activate

# Mac / Linux
source flight_agent/fvenv/bin/activate
```

**Step 3 — Install dependencies**
```bash
pip install -r flight_agent/requirements.txt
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
python -m flight_agent.main
```

You will see:
```
=======================================================
   Flight Booking Agent (Standalone - LangGraph)
=======================================================
Type your request below. Type 'exit' to quit.

You:
```

Type a question and press Enter. Type `exit` to quit.

---

### Mode 2 — A2A Server (used by the Travel Agent)

```bash
python -m flight_agent.a2a.server
```

The server starts on `http://localhost:8001`.

| Endpoint | Method | Purpose |
|---|---|---|
| `/.well-known/agent-card.json` | GET | Returns this agent's capabilities (discovery) |
| `/` | POST | Receives tasks from the Travel Agent |

---

## Try These 3 Queries

Each query below is designed to exercise a specific tool. Paste them into the standalone CLI one at a time.

---

### Query 1 — Search Flights (`search_flights` tool)

> **"List which flights are available from JFK to Paris on 2025-06-20?"**

**What the agent does:**
- Calls `search_flights(origin="JFK", destination="CDG", date="2025-06-20")`
- Returns all 3 JFK→CDG flights with times, duration, stops, and available cabin classes

**Expected output (summarized):**
```
Found 3 flights:
  AF1234 | Air France     — 10:30 → 00:05+1 | 7h35m | non-stop | Economy, Business, First
  DL4521 | Delta Airlines — 18:00 → 08:30+1 | 8h30m | non-stop | Economy, Business
  BA0117 | British Airways — 22:15 → 13:45+1 | 9h30m | 1 stop   | Economy
```

---

### Query 2 — Check Seat Availability (`check_seat_availability` tool)

> **"Are there any business class seats left on flight AF1234?"**

**What the agent does:**
- May first confirm the flight exists via `search_flights`
- Calls `check_seat_availability(flight_id="AF1234", cabin_class="business")`
- Returns how many seats are left (or SOLD OUT)

**Expected output (summarized):**
```
Flight AF1234 | Business class: AVAILABLE — 3 seat(s) remaining.
```

*Bonus: try asking about **first class** on AF1234 — it is intentionally sold out!*

---

### Query 3 — Full Booking Cost (`get_price_breakdown` tool)

> **"How much would it cost for 2 passengers to fly economy on flight DL4521?"**

**What the agent does:**
- Calls `get_price_breakdown(flight_id="DL4521", cabin_class="economy", passengers="2")`
- Multiplies base fare, taxes, and fees by 2 and returns the total

**Expected output (summarized):**
```
Price for 2 passenger(s) on DL4521 (Economy):
  Base Fare : $680
  Taxes     : $130
  Fees      : $36
  Total     : $846 USD
```

---

### Bonus — All 3 Tools in One Query

> **"I want to fly from JFK to Paris on June 20, 2025. Find the cheapest non-stop economy option with seats available and tell me the total price for 2 people."**

The agent will chain all three tools automatically:
`search_flights` → `check_seat_availability` → `get_price_breakdown`

---

## How the ReAct Loop Works — Step by Step

Here is exactly what happens inside the agent when you ask the bonus query above:

```
You: "Find cheapest non-stop economy on JFK→CDG for 2 people on 2025-06-20"
                        │
                        ▼
          LLM reads question + system prompt
          "I should search for flights first"
                        │
                        ▼
          Tool call → search_flights("JFK", "CDG", "2025-06-20")
          Result   → AF1234, DL4521, BA0117 returned
                        │
                        ▼
          LLM reads results
          "DL4521 looks cheapest at $340 base. Let me check availability."
                        │
                        ▼
          Tool call → check_seat_availability("DL4521", "economy")
          Result   → AVAILABLE — 27 seats remaining
                        │
                        ▼
          LLM reads result
          "Seats are open. Now I need the full price for 2 passengers."
                        │
                        ▼
          Tool call → get_price_breakdown("DL4521", "economy", "2")
          Result   → $340*2 + $65*2 + $18*2 = $846 total
                        │
                        ▼
          LLM reads result
          "I have everything. I'll write the final answer now."
                        │
                        ▼
Agent: "The cheapest non-stop economy option is DL4521 (Delta Airlines)
        departing at 18:00. For 2 passengers:
        Base Fare: $680 | Taxes: $130 | Fees: $36 | Total: $846 USD"
```

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `GROQ_API_KEY not found` | `.env` file missing or in wrong folder | Create `.env` in the root `A2A/` folder |
| `ModuleNotFoundError` | Wrong venv activated or packages not installed | Run `pip install -r flight_agent/requirements.txt` |
| `No flights found` | You used a route or date not in the mock data | Use JFK→CDG or LAX→CDG on 2025-06-20 only |
| `no compatible transports found` | A2A client/server config issue | Ensure `protocol_binding="JSONRPC"` is set in `AgentInterface` in `server.py` |

---

## Dependencies

| Package | Why it's needed |
|---|---|
| `langgraph` | Builds and runs the ReAct agent loop |
| `langchain-groq` | Connects LangGraph to the Groq API (ChatGroq class) |
| `langchain-core` | Base types: `HumanMessage`, `@tool`, etc. |
| `python-dotenv` | Loads `GROQ_API_KEY` from the `.env` file |
| `a2a-sdk[http-server]` | A2A protocol client + server utilities |
| `uvicorn` | ASGI server that runs the Starlette web app |
