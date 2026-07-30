# Phase 4 — Agent Execution & Returning the Result

> **Goal:** The LangGraph agent performs all AI reasoning and tool execution. The result is then converted back into an A2A Artifact and returned to the Travel Agent over the same HTTP connection.

---

## Flow

```mermaid
flowchart TD
    A(["🤖 Agent Executor\ninvokes LangGraph"]):::start --> B

    B{{"<code>agent.invoke&#40;&#123;'input': user_query&#125;&#41;</code>"}}:::invoke

    B --> C["<b>LangGraph ReAct</b> — reasoning loop<br/>─────────────────────────────<br/>🔍 <code>search_flights()</code><br/>💺 <code>check_seat_availability()</code><br/>💰 <code>get_price_breakdown()</code><br/><i>(private — invisible to Travel Agent)</i>"]:::langgraph
    C --> D
    D["LangGraph returns raw output to Executor<br/><i>(string / dict / AIMessage object)</i>"]:::result

    D --> E["<b>Executor repacks:</b><br/>Raw LangGraph output → <b>A2A Artifact</b><br/>Task Status → <b>Completed</b>"]:::repack

    E --> F["Completed Task returned to<br/><b>DefaultRequestHandler</b>"]:::handler

    F --> G{{"JSON-RPC Response sent<br/>over <b>same HTTP connection</b>"}}:::http

    G --> H["<b>Travel Agent</b> receives response<br/>Extracts Artifact text<br/>from completed Task"]:::travel

    H --> I["ADK LLM uses the Artifact<br/>as tool output → formulates<br/><b>final user response</b>"]:::final

    I --> J(["✅ User sees the answer"]):::done

    classDef start    fill:#1a1a2e,stroke:#e94560,color:#fff
    classDef done     fill:#0f3460,stroke:#4ecca3,color:#fff
    classDef invoke   fill:#2d1b4e,stroke:#fd79a8,color:#fd79a8
    classDef langgraph fill:#1a3a2e,stroke:#f5a623,color:#fff
    classDef result   fill:#16213e,stroke:#74b9ff,color:#e0e0e0
    classDef repack   fill:#1a3a4a,stroke:#a29bfe,color:#fff,font-weight:bold
    classDef handler  fill:#1a3a2e,stroke:#f5a623,color:#e0e0e0
    classDef http     fill:#2d1b4e,stroke:#55efc4,color:#fff
    classDef travel   fill:#16213e,stroke:#4ecca3,color:#e0e0e0
    classDef final    fill:#16213e,stroke:#74b9ff,color:#e0e0e0
```

---

## Request ↔ Response Symmetry

The Executor is a two-way bridge. Notice the mirror structure:

| Direction | Container | Carries |
|---|---|---|
| **Incoming** (Task → LangGraph) | `Task → Message → Text Part` | User query |
| **Outgoing** (LangGraph → Task) | `Task → Artifact → Text Part` | Raw LangGraph output (string/AIMessage) wrapped as flight results |

The shape is identical — only `Message` flips to `Artifact` and status becomes `Completed`.

---

## A2A Communication Patterns

Your project uses **synchronous request-response** (Pattern 1). The A2A protocol also supports three other patterns for long-running tasks:

```mermaid
flowchart LR
    subgraph P1["① Sync (your project)"]
        direction TB
        s1["POST"] --> s2["Wait..."] --> s3["Response"]
    end

    subgraph P2["② Polling"]
        direction TB
        p1["POST → Task ID"] --> p2["GET status?"] --> p3["GET status?"] --> p4["Completed"]
    end

    subgraph P3["③ Streaming"]
        direction TB
        st1["POST"] --> st2["Partial update"] --> st3["Partial update"] --> st4["Final result"]
    end

    subgraph P4["④ Push Notification"]
        direction TB
        n1["POST"] --> n2["Disconnect"] --> n3["Server pushes\nwhen done"]
    end

    style P1 fill:#1a3a2e,stroke:#4ecca3,color:#fff
    style P2 fill:#16213e,stroke:#74b9ff,color:#e0e0e0
    style P3 fill:#2d1b4e,stroke:#a29bfe,color:#e0e0e0
    style P4 fill:#1a3a4a,stroke:#f5a623,color:#e0e0e0
```

In Pattern 1, the HTTP connection stays **open** while LangGraph executes. The response travels back on the **same connection** — no second HTTP request is made.

---

## The Executor in One Sentence

> The Agent Executor acts as a two-way bridge: it translates an incoming A2A Task into a LangGraph request, and after LangGraph finishes, translates the result back into an A2A Artifact inside a completed Task — returned to the Travel Agent over the same HTTP connection.
