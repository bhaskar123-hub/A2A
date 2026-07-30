# Phase 2 — User Request → Routing → A2A Task Creation

> **Goal:** The Travel Agent receives a natural language query, uses the LLM to decide which sub-agent should handle it, creates an A2A Task, and dispatches it via HTTP POST.

---

## Flow

```mermaid
flowchart TD
    A(["👤 User sends a natural language query"]):::start --> B

    B["<b>Travel Agent (ADK)</b> receives the query<br/>Query is treated as a <b>Message</b>"]:::agent

    B --> C

    C["<b>LLM reasons using:</b><br/>─────────────────────────────<br/>① User Message<br/>② System Prompt<br/>③ Agent Card skill descriptions"]:::llm

    C --> D{{"Which specialized agent<br/>should handle this?"}}:::decision

    D -->|flight-related| E["Selects tool:<br/><code>call_flight_agent()</code>"]:::tool
    D -->|hotel-related| F["Selects tool:<br/><code>call_hotel_agent()</code>"]:::tool

    E --> G
    F --> G

    G["<b>A2A Client</b> wraps the Message<br/>into a <b>Task</b><br/><i>(opens a work ticket)</i>"]:::task

    G --> H["Task is wrapped in a<br/><b>JSON-RPC request</b><br/><code>method: tasks/send</code>"]:::jsonrpc

    H --> I{{"HTTP POST<br/>to target agent's A2A server"}}:::http

    I --> J["✈️ Flight Agent<br/>A2A Server<br/>port 8001"]:::subagent
    I --> K["🏨 Hotel Agent<br/>A2A Server<br/>port 8002"]:::subagent

    classDef start    fill:#1a1a2e,stroke:#e94560,color:#fff
    classDef agent    fill:#16213e,stroke:#4ecca3,color:#fff
    classDef llm      fill:#2d1b4e,stroke:#a29bfe,color:#e0e0e0
    classDef decision fill:#1a3a2e,stroke:#f5a623,color:#fff
    classDef tool     fill:#16213e,stroke:#f5a623,color:#f5a623,font-weight:bold
    classDef task     fill:#1a3a4a,stroke:#74b9ff,color:#fff
    classDef jsonrpc  fill:#16213e,stroke:#fd79a8,color:#fd79a8
    classDef http     fill:#2d1b4e,stroke:#55efc4,color:#fff
    classDef subagent fill:#1a3a4a,stroke:#74b9ff,color:#e0e0e0
```

---

## The A2A Routing Principle

> The Travel Agent routes based on the Flight Agent's **advertised skills**, not its internal tools.
> Once the Task reaches the Flight Agent, the Flight Agent independently decides how to use its own tools to fulfill that skill.

This separates two distinct responsibilities:

| Role | Agent | Concern |
|---|---|---|
| **Orchestration** | Travel Agent | *Which* agent should handle this? |
| **Execution** | Flight / Hotel Agent | *How* to fulfill the request? |

---

## The Task Structure

When the A2A client creates a Task, it acts as a **work ticket** — a container that tracks the entire lifecycle of the work.

```
Task
├── Task ID          → unique identifier
├── Status           → submitted / working / completed / failed
├── Message          → the actual request (see below)
├── Metadata         → optional context
└── Artifacts        → outputs produced by the agent (added later)
```

### Message → Parts

The Message inside the Task is not plain text. It holds one or more **Parts** — the smallest content unit.

```
Task
└── Message
      └── Parts
            ├── Text Part      → "Find me a flight from Bangalore to Delhi tomorrow."
            ├── Image Part     → inline image or image URL
            ├── File Part      → PDF, audio, video
            └── Data Part      → structured JSON
```

This hierarchy makes A2A **multimodal by design** — the Task structure never changes regardless of content type.

---

## JSON-RPC Wrapping

The Task is serialized and wrapped in a JSON-RPC envelope before being sent:

```
JSON-RPC Request
├── method      → "tasks/send"
├── id          → unique request ID
└── params
      └── Task  → { id, status, message: { parts: [...] } }
```

This becomes the body of an **HTTP POST** to the sub-agent's A2A server endpoint.
