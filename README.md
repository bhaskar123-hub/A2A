# A2A Multi-Agent Demo

A hands-on demo of Google's **Agent-to-Agent (A2A) protocol** using three agents built on different frameworks — LangGraph, CrewAI, and Google ADK.

> **Tip for VS Code users:** Install the **Markdown Preview Enhanced** extension to render the `.md` files in this project beautifully. Search for it in the Extensions panel (`Ctrl+Shift+X` / `Cmd+Shift+X`).

---

## What's inside

| Agent | Framework | Port | Role |
|---|---|---|---|
| `flight_agent/` | LangGraph (ReAct) | 8001 | Searches flights |
| `hotel_agent/` | CrewAI (Sequential) | 8002 | Searches hotels |
| `travel_agent/` | Google ADK | 8000 | Orchestrator — talks to both |

Each agent has its own **README** and **requirements.txt** inside its folder.

---

## Prerequisites

- **Python 3.11** — all three virtual environments must be created with Python 3.11
- **Groq API key** — free at [console.groq.com](https://console.groq.com)
- **3 terminal windows** — each agent runs as a separate server

---

## One-time Setup

### 1. Clone / extract the project

```
A2A/
├── .env                  ← you create this (see step 2)
├── flight_agent/
├── hotel_agent/
└── travel_agent/
```

### 2. Create the `.env` file

Create a file named `.env` in the **root `A2A/` folder** (not inside any agent folder):

```
GROQ_API_KEY=your_groq_api_key_here
```

Get your key from [console.groq.com](https://console.groq.com) → API Keys.

---

### 3. Set up each agent's virtual environment

Each agent has an **isolated virtual environment**. Repeat these steps for all three agents.

#### Windows

```powershell
# Flight Agent
cd A2A\flight_agent
py -3.11 -m venv fvenv
fvenv\Scripts\activate
pip install -r requirements.txt
deactivate

# Hotel Agent
cd ..\hotel_agent
py -3.11 -m venv hvenv
hvenv\Scripts\activate
pip install -r requirements.txt
deactivate

# Travel Agent
cd ..\travel_agent
py -3.11 -m venv tvenv
tvenv\Scripts\activate
pip install -r requirements.txt
deactivate
```

#### macOS / Linux

```bash
# Flight Agent
cd A2A/flight_agent
python3.11 -m venv fvenv
source fvenv/bin/activate
pip install -r requirements.txt
deactivate

# Hotel Agent
cd ../hotel_agent
python3.11 -m venv hvenv
source hvenv/bin/activate
pip install -r requirements.txt
deactivate

# Travel Agent
cd ../travel_agent
python3.11 -m venv tvenv
source tvenv/bin/activate
pip install -r requirements.txt
deactivate
```

---

## Running the Demo

Open **3 separate terminals**, one per agent. Start them **in order**.

### Terminal 1 — Flight Agent (port 8001)

**Windows**
```powershell
cd A2A\flight_agent
fvenv\Scripts\activate
python main.py
```

**macOS / Linux**
```bash
cd A2A/flight_agent
source fvenv/bin/activate
python main.py
```

---

### Terminal 2 — Hotel Agent (port 8002)

**Windows**
```powershell
cd A2A\hotel_agent
hvenv\Scripts\activate
python main.py
```

**macOS / Linux**
```bash
cd A2A/hotel_agent
source hvenv/bin/activate
python main.py
```

---

### Terminal 3 — Travel Agent (port 8000)

**Windows**
```powershell
cd A2A\travel_agent
tvenv\Scripts\activate
python main.py
```

**macOS / Linux**
```bash
cd A2A/travel_agent
source tvenv/bin/activate
python main.py
```

Once all three are running, open your browser at **[http://localhost:8000](http://localhost:8000)** to interact with the Travel Agent.

---

## Verify agents are running

Each agent exposes an Agent Card endpoint. You can check them in your browser or with `curl`:

```
http://localhost:8001/.well-known/agent-card.json   ← Flight Agent
http://localhost:8002/.well-known/agent-card.json   ← Hotel Agent
```

---

## Common Issues

| Error | Cause | Fix |
|---|---|---|
| `GROQ_API_KEY not found` | `.env` missing or wrong location | Create `.env` in root `A2A/` folder |
| `Address already in use` | Port occupied by a previous run | Kill the old process or restart terminal |
| `ModuleNotFoundError` | Wrong venv activated | Make sure you activated the correct venv for each agent |
| Flight/Hotel agent not found | Travel Agent started before sub-agents | Start flight + hotel agents first, then travel agent |
