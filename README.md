# grok-multiagent-sim

> Autonomously built using **[NEO](https://heyneo.so)** — an autonomous AI Agent that plans, codes, and ships projects end-to-end.

A Python-based multi-agent simulation environment that leverages the `x-ai/grok-4.20-multi-agent-beta` model via OpenRouter. The system implements a sequential pipeline of three specialized agents — **Researcher**, **Analyst**, and **Synthesizer** — with a **live CLI dashboard** featuring real-time terminal graphs powered by `plotext` and `rich`.

## Architecture

```
User Task
    │
    ▼
┌─────────────┐
│  Researcher │  ── Gathers facts and relevant information  [cyan]
└──────┬──────┘
       │ research output + metrics
       ▼
┌─────────────┐
│   Analyst   │  ── Identifies patterns, trends, risks, opportunities  [magenta]
└──────┬──────┘
       │ analysis output + metrics
       ▼
┌─────────────┐
│ Synthesizer │  ── Produces final integrated answer  [green]
└──────┬──────┘
       │
       ▼
  Live Dashboard (rich.live.Live + 3× plotext graphs)
       │
       ▼
  run_log.json + Full Rich Terminal Output + 4-chart Final Dashboard
```

## Project Structure

```
grok-multiagent-sim/
├── .env               # API keys and configuration (not committed)
├── config.py          # Configuration module (loads .env settings)
├── orchestrator.py    # AgentOrchestrator with streaming metrics pipeline
├── sim.py             # CLI simulation runner with enhanced live dashboard & graphs
├── requirements.txt   # Python dependencies
├── run_log.json       # Auto-generated session log (created at runtime)
└── README.md          # This file
```

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Create a `.env` file in the project root:

```env
OPENROUTER_API_KEY=your_openrouter_api_key_here
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
MODEL_NAME=x-ai/grok-4.20-multi-agent-beta
```

## Usage

### Run with Default Task

```bash
python sim.py
```

Default task: *"What are the implications of multi-agent AI systems in financial trading?"*

### Run with Custom Task

```bash
python sim.py --task "Explain the impact of quantum computing on cryptography"
```

### Help

```bash
python sim.py --help
```

---

## Enhanced Graphical CLI Dashboard

### Agent Color Scheme

Each agent has a **distinct, vibrant color** applied consistently across all charts, panels, borders, and the metrics table:

| Agent | Role | Color | Plotext Code | Rich Border | Usage |
|-------|------|-------|--------------|-------------|-------|
| 🔬 Researcher | Facts Gatherer | **Cyan** | `cyan+` | `cyan` | Bar chart, scatter dot, panel border, table row |
| 📊 Analyst | Pattern Identifier | **Magenta** | `magenta+` | `magenta` | Bar chart, scatter dot, panel border, table row |
| ✨ Synthesizer | Answer Producer | **Green** | `green+` | `green` | Bar chart, scatter dot, panel border, table row |

> **Design principle**: Pending agents always render in `gray` (zero-height placeholder bars) so the color mapping is unambiguous — a colored bar means that agent has completed its stage.

### Live Dashboard (during pipeline execution)

A `rich.live.Live` dashboard is displayed and updated in real time as each agent completes its stage. It contains **four sections** and **three simultaneous charts**:

```
╔══════════════════════════════════════════════════════════════════════════╗
║  🤖  Grok Multi-Agent Simulation  ·  <task summary>                     ║  ← Header
╠══════════════════════════════════════════════════════════════════════════╣
║  📈 Agent Metrics                                                        ║  ← Status table
║  Agent              │ Status     │ Time(s) │ Words │ Chars │ Wds/s      ║
║  🔬 Researcher      │ ✅ Done    │  18.15  │  954  │ 7249  │  52.6      ║
║  📊 Analyst         │ ⏳ Running │    —    │   —   │   —   │   —        ║
║  ✨ Synthesizer     │ ⬜ Pending │    —    │   —   │   —   │   —        ║
╠══════════════╦═══════════════════╦═══════════════════════════════════════╣
║ 📊 Word Count║ ⏱ Timing         ║ ⚡ Throughput                         ║  ← 3 charts
║ [bar chart]  ║ [line+scatter]    ║ [horiz bar]                          ║
╠══════════════╩═══════════════════╩═══════════════════════════════════════╣
║  ⏳ Running: Analyst  ·  Stage 2/3  ·  Elapsed: 20.1s                   ║  ← Footer
╚══════════════════════════════════════════════════════════════════════════╝
```

### Live Chart Descriptions

| Chart | Type | Theme | Description |
|-------|------|-------|-------------|
| **📊 Word Count** | Vertical bar | `pro` | Words produced per agent. Each bar uses the agent's assigned color. Pending agents show gray zero-bars. Grid lines enabled. |
| **⏱ Timing** | Line + scatter | `pro` | Wall-clock seconds per stage. White braille connecting line; per-agent colored scatter dots at each data point. Grid lines enabled. |
| **⚡ Throughput** | Horizontal bar | `pro` | Words-per-second output rate per agent. Horizontal orientation for easy comparison. Grid lines enabled. |

All charts use:
- **Theme**: `pro` (dark background, high contrast)
- **Grid lines**: both horizontal and vertical enabled via `plt.grid(True, True)`
- **Axis labels**: x-axis and y-axis clearly labelled with units
- **Constrained dimensions**: `LIVE_CHART_WIDTH=52`, `LIVE_CHART_HEIGHT=10` — sized to fit cleanly inside Rich panels without wrapping or clipping

### Final Performance Dashboard (after pipeline completes)

After the live display closes, a **4-chart static dashboard** is printed in two rows:

```
Row 1:  📊 Word Count by Agent  |  ⏱ Processing Time (s)
Row 2:  🔡 Character Count      |  ⚡ Throughput (Words/s)
```

Followed by a **6-column performance summary table**:

```
🏆 Agent Performance Summary
┏━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━┓
┃ Agent                  ┃  Time (s) ┃   Words ┃   Chars ┃  Words/s ┃  Chars/s ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━╋━━━━━━━━━━━╋━━━━━━━━━╋━━━━━━━━━╋━━━━━━━━━━╋━━━━━━━━━━┫
┃ 🔬 Researcher Agent    ┃     18.15 ┃     954 ┃    7249 ┃     52.6 ┃      399 ┃
┃ 📊 Analyst Agent       ┃     17.79 ┃     873 ┃    6962 ┃     49.1 ┃      391 ┃
┃ ✨ Synthesizer Agent   ┃      9.12 ┃     798 ┃    6333 ┃     87.5 ┃      694 ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━┻━━━━━━━━━┻━━━━━━━━━┻━━━━━━━━━━┻━━━━━━━━━━┛
```

### How the Graphical Dashboard Works (Technical)

1. **`orchestrator.py` — Streaming metrics generator**  
   `run_pipeline_streaming()` yields `start` and `done` events per stage. Each `done` event includes a `metrics` dict:
   - `elapsed_seconds` — wall-clock time for the API call
   - `char_count` — characters in the response
   - `word_count` — approximate word count
   - `prompt_chars` — size of the input prompt

2. **`sim.py` — Chart builder functions**  
   Four dedicated builder functions each call `plt.clf()` → `plt.plotsize()` → `plt.theme('pro')` → plot data → `plt.grid(True, True)` → `plt.xlabel/ylabel()` → `plt.build()` and return an ANSI string:
   - `build_word_count_bar()` — vertical bar, per-agent colors
   - `build_timing_line()` — line + scatter, white line + colored dots
   - `build_throughput_bar()` — horizontal bar, per-agent colors
   - `build_chars_bar()` — vertical bar for final view

3. **`sim.py` — Live dashboard consumer**  
   `run_simulation()` consumes streaming events inside `rich.live.Live`. On each event, `_build_dashboard()` rebuilds the `rich.layout.Layout` with three chart panels side-by-side, a metrics table, and a spinner footer.

4. **`plotext` → `rich` integration**  
   `plt.build()` returns a plain ANSI string. This is wrapped in `rich.text.Text(chart_str, no_wrap=True, overflow="crop")` inside a `rich.panel.Panel` with `box.HEAVY` borders. The `no_wrap=True` + `overflow="crop"` settings prevent text wrapping artifacts inside the Rich layout.

---

## Agents

| Agent | Role | Description |
|-------|------|-------------|
| **🔬 Researcher** | Facts Gatherer | Collects comprehensive, accurate facts and historical context |
| **📊 Analyst** | Pattern Identifier | Identifies trends, risks, opportunities, and correlations |
| **✨ Synthesizer** | Answer Producer | Integrates research and analysis into a final coherent answer |

---

## Output

### Terminal Output
The simulation produces two phases of terminal output:

**Phase 1 — Live Dashboard** (during pipeline execution):
- Real-time metrics table with agent status (✅ Done / ⏳ Running / ⬜ Pending) and Words/s column
- Live-updating plotext bar chart (word counts, agent colors)
- Live-updating plotext line+scatter chart (processing times, agent colors)
- Live-updating plotext horizontal bar chart (throughput words/s)
- Spinner footer with current agent name, stage progress, and elapsed time

**Phase 2 — Static Output** (after pipeline completes):
- Full agent response panels styled per agent color (Researcher=cyan, Analyst=magenta, Synthesizer=green)
- 4-chart final performance dashboard (word count, timing, char count, throughput)
- 6-column performance summary table (time, words, chars, words/s, chars/s)

### Log File (`run_log.json`)

Each simulation run appends a structured entry to `run_log.json`:

```json
[
  {
    "session_id": "20240319T120000Z",
    "timestamp": "2024-03-19T12:00:00+00:00",
    "elapsed_seconds": 45.11,
    "task": "Your task here",
    "agents": {
      "researcher": {
        "role": "researcher",
        "output": "...",
        "metrics": {
          "elapsed_seconds": 18.15,
          "char_count": 7249,
          "word_count": 954,
          "prompt_chars": 95
        }
      },
      "analyst":     { "role": "analyst",     "output": "...", "metrics": { "..." } },
      "synthesizer": { "role": "synthesizer", "output": "...", "metrics": { "..." } }
    }
  }
]
```

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `openai` | ≥1.0.0 | OpenRouter API client (OpenAI-compatible) |
| `rich` | ≥13.0.0 | Terminal formatting, live layout, styled panels, tables |
| `python-dotenv` | ≥1.0.0 | Environment variable management from `.env` |
| `plotext` | ≥5.2.0 | Terminal-native bar, line, and scatter charts for live CLI graphs |

---

## Model

This project uses `x-ai/grok-4.20-multi-agent-beta` via the [OpenRouter](https://openrouter.ai) API.
The model name is configurable via the `MODEL_NAME` environment variable in `.env`.

---

## Built With NEO

This project was autonomously built using **[NEO](https://heyneo.so)** — an autonomous AI Agent that plans, codes, and ships projects end-to-end.
