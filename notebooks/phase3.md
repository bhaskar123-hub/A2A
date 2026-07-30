# Phase 3 — Flight Agent Receives the A2A Task

> **Goal:** The Flight Agent receives the incoming A2A Task, validates it, and hands it to the Agent Executor — the bridge between the A2A protocol and LangGraph.

---

## Flow

```mermaid
flowchart TD
    A(["📨 HTTP POST arrives\nfrom Travel Agent"]):::start --> B

    B["<b>Flight Agent A2A Server</b><br/>Communication layer receives the request<br/><i>(LangGraph is still unaware)</i>"]:::server

    B --> C["<b>DefaultRequestHandler</b><br/>─────────────────────────────<br/>① Validates the JSON-RPC envelope<br/>② Parses the incoming Task<br/>③ Determines the correct executor<br/>④ Forwards the Task"]:::handler

    C --> D["<b>FlightAgentExecutor</b><br/><i>Bridge Layer</i><br/>A2A Protocol ⇄ LangGraph"]:::bridge

    D --> E["<b>Unpack the Task</b><br/>─────────────────────────────<br/>Task → Message → Text Part<br/><i>'Find me a flight from Bangalore<br/>to Delhi tomorrow.'</i>"]:::unpack

    E --> F{{"Invoke LangGraph agent<br/><code>agent.invoke&#40;&#123;'input': user_query&#125;&#41;</code>"}}:::invoke

    F --> G(["🤖 LangGraph ReAct Agent\ntakes over"]):::done

    classDef start   fill:#1a1a2e,stroke:#e94560,color:#fff
    classDef done    fill:#0f3460,stroke:#4ecca3,color:#fff
    classDef server  fill:#16213e,stroke:#74b9ff,color:#e0e0e0
    classDef handler fill:#1a3a2e,stroke:#f5a623,color:#fff
    classDef bridge  fill:#2d1b4e,stroke:#a29bfe,color:#e0e0e0,font-weight:bold
    classDef unpack  fill:#1a3a4a,stroke:#4ecca3,color:#fff
    classDef invoke  fill:#16213e,stroke:#fd79a8,color:#fd79a8
```

---

## The Three Layers

Every A2A agent has three distinct, non-overlapping layers:

```
┌─────────────────────────────────────────┐
│  A2A Communication Layer                │
│  HTTP · JSON-RPC · DefaultRequestHandler│
└──────────────────┬──────────────────────┘
                   │
┌──────────────────▼──────────────────────┐
│  Bridge Layer                           │
│  FlightAgentExecutor                    │
└──────────────────┬──────────────────────┘
                   │
┌──────────────────▼──────────────────────┐
│  AI Layer                               │
│  LangGraph ReAct + Tools + LLM          │
└─────────────────────────────────────────┘
```

| Layer | Component | Responsibility |
|---|---|---|
| **Communication** | A2A Server + DefaultRequestHandler | HTTP transport, JSON-RPC validation, Task parsing |
| **Bridge** | FlightAgentExecutor | Translate A2A ↔ LangGraph; unpack & repack |
| **AI** | LangGraph ReAct Agent | Reasoning, tool selection, response generation |

---

## The DefaultRequestHandler — The Receptionist

The A2A Server does **not** call the Agent Executor directly.
The **DefaultRequestHandler** sits in between — it belongs to the A2A server infrastructure, while the Agent Executor belongs to your application logic.

```
HTTP POST  →  DefaultRequestHandler  →  FlightAgentExecutor.execute()
```

---

## The Agent Executor — Full Responsibilities

Unpacking the message is only the *first* of the executor's responsibilities. The full lifecycle:

1. Receive the A2A Task from the Request Handler
2. **Unpack** — extract the user's Message from the Task
3. **Translate** — convert the A2A request into the format LangGraph expects
4. **Invoke** the LangGraph agent
5. **Wait** for the LangGraph response
6. **Repack** — convert the LangGraph response into an A2A Artifact
7. Return the completed Task back to the A2A Server
