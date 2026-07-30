# Phase 1 — Agent Discovery

> **Goal:** Before handling any user request, the Travel Agent must learn **what specialized agents exist** and **what capabilities they provide**.

---

## Flow

```mermaid
flowchart TD
    A(["🚀 Travel Agent Starts"]):::start --> B

    B["<b>URLs already configured</b><br/>─────────────────────<br/>Flight Agent → localhost:8001<br/>Hotel Agent  → localhost:8002"]:::config
    B --> C["<code>discover_agents()</code> is called"]:::action

    C --> D["<b>A2ACardResolver</b> is created<br/><i>(acts as A2A Client)</i>"]:::client

    D --> E{{"HTTP GET sent to each agent<br/><code>GET /.well-known/agent-card.json</code>"}}:::request

    E --> F["✈️ Flight Agent Server<br/>port 8001<br/>Returns Agent Card JSON"]:::agent
    E --> G["🏨 Hotel Agent Server<br/>port 8002<br/>Returns Agent Card JSON"]:::agent

    F --> H
    G --> H

    H["<b>Travel Agent parses both Agent Cards</b><br/>─────────────────────────────<br/>Extracts:  Name · Description · Skills · URL"]:::parse

    H --> I["Stored in Python objects<br/>for routing decisions"]:::store

    I --> J["System prompt built <b>dynamically</b><br/>with real skill descriptions from cards"]:::prompt

    J --> K(["✅ Ready to accept user queries"]):::done

    classDef start    fill:#1a1a2e,stroke:#e94560,color:#fff,rx:20
    classDef done     fill:#0f3460,stroke:#4ecca3,color:#fff,rx:20
    classDef config   fill:#16213e,stroke:#4ecca3,color:#e0e0e0
    classDef action   fill:#16213e,stroke:#f5a623,color:#f5a623,font-weight:bold
    classDef client   fill:#16213e,stroke:#a29bfe,color:#a29bfe
    classDef request  fill:#2d1b4e,stroke:#fd79a8,color:#fff
    classDef agent    fill:#1a3a4a,stroke:#74b9ff,color:#e0e0e0
    classDef parse    fill:#1a3a4a,stroke:#4ecca3,color:#fff
    classDef store    fill:#16213e,stroke:#55efc4,color:#e0e0e0
    classDef prompt   fill:#16213e,stroke:#f5a623,color:#f5a623
```

---

## The Core Concept

The Travel Agent already knows **where** the sub-agents are — their URLs are pre-configured.
Discovery is about learning **what** they can do.

| | Flight Agent | Hotel Agent |
|---|---|---|
| 🟢 **Already known** | `http://localhost:8001` | `http://localhost:8002` |
| 🔍 **Discovered at startup** | Name, Description, Skills | Name, Description, Skills |

---

## What is an Agent Card?

An Agent Card is a **public capability declaration** — like a business card for an agent.
It answers: *Who am I? What can I do? Where can I be reached?*

The critical design rule is **Skills are public, Tools are private**:

| Exposed in Agent Card ✅ | Hidden inside the agent 🔒 |
|---|---|
| `"Search Flights"` (skill) | `search_flights()` (tool function) |
| Agent name & description | LangGraph / ReAct internals |
| Endpoint URL | `check_seat_availability()` |
| | `get_price_breakdown()` |

This keeps the implementation private while allowing other agents to understand capabilities.

---

## What the Travel Agent Stores

After parsing both Agent Cards, the Travel Agent stores a routing map:

```python
{
    "flight": {
        "name":   "Flight Agent",
        "skills": "Search Flights",
        "url":    "http://localhost:8001"
    },
    "hotel": {
        "name":   "Hotel Agent",
        "skills": "Search Hotels",
        "url":    "http://localhost:8002"
    }
}
```

This drives **dynamic system prompt construction** — the Travel Agent never hardcodes what sub-agents can do.
If a sub-agent updates its skills in the future, the Travel Agent automatically picks up the change on next startup.
