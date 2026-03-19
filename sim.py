"""Simulation Runner for the grok-multiagent-sim project.

Provides a CLI interface for running the multi-agent pipeline, displays a
live Rich dashboard with enhanced terminal plots (via plotext) showing running
metrics for each agent stage, and persists session logs to 'run_log.json'.

Dashboard features:
  - Distinct vibrant colors per agent (Researcher=cyan, Analyst=magenta, Synthesizer=green)
  - 'pro' theme with dark background for maximum contrast
  - Grid lines enabled on all charts
  - Clearly labelled x/y axes with units
  - Constrained plot dimensions to prevent wrapping/clipping inside Rich panels
  - Three chart types: grouped bar (word count), line+scatter (timing), horizontal
    bar (chars-per-second throughput)

Usage:
    python sim.py --task "Your question here"
    python sim.py  # Uses default demo task
"""

import argparse
import json
import logging
import sys
import os
import time
from datetime import datetime, timezone

import plotext as plt
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.rule import Rule
from rich.layout import Layout
from rich.live import Live
from rich.spinner import Spinner
from rich.table import Table
from rich.align import Align
from rich.columns import Columns
from rich import box

from orchestrator import AgentOrchestrator

# Logging is configured by config.py at import time; get a module-level logger here.
logger = logging.getLogger(__name__)

# Rich console instance
console = Console()

# Log file path
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_log.json")

# ---------------------------------------------------------------------------
# Agent display configuration
# Researcher = cyan+, Analyst = magenta+, Synthesizer = green+
# ---------------------------------------------------------------------------
AGENT_CONFIG = {
    "researcher": {
        "title": "🔬 Researcher Agent",
        "border_style": "cyan",
        "title_style": "bold cyan",
        "color": "cyan",
        "rich_color": "cyan",
        "plt_color": "cyan+",          # bright cyan for plotext bars/lines
        "plt_color_rgb": (0, 230, 255), # RGB fallback for scatter points
    },
    "analyst": {
        "title": "📊 Analyst Agent",
        "border_style": "magenta",
        "title_style": "bold magenta",
        "color": "magenta",
        "rich_color": "magenta",
        "plt_color": "magenta+",
        "plt_color_rgb": (255, 0, 220),
    },
    "synthesizer": {
        "title": "✨ Synthesizer Agent",
        "border_style": "green",
        "title_style": "bold green",
        "color": "green",
        "rich_color": "green",
        "plt_color": "green+",
        "plt_color_rgb": (0, 255, 128),
    },
}

AGENT_ORDER = ["researcher", "analyst", "synthesizer"]
AGENT_LABELS = ["Researcher", "Analyst", "Synthesizer"]

# Plotext color list aligned to AGENT_ORDER
AGENT_PLT_COLORS = [AGENT_CONFIG[r]["plt_color"] for r in AGENT_ORDER]

DEFAULT_TASK = "What are the implications of multi-agent AI systems in financial trading?"

# ---------------------------------------------------------------------------
# Chart dimension constants — tuned so plots sit cleanly inside Rich panels
# ---------------------------------------------------------------------------
# Live dashboard charts (inside a Rich Layout panel)
LIVE_CHART_WIDTH = 52
LIVE_CHART_HEIGHT = 10

# Final static charts (printed after pipeline completes)
FINAL_CHART_WIDTH = 56
FINAL_CHART_HEIGHT = 13


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _reset_plot(width: int, height: int, theme: str = "pro") -> None:
    """Reset plotext state and apply consistent base styling.

    Args:
        width: Plot canvas width in characters.
        height: Plot canvas height in characters.
        theme: Plotext theme name to apply (default 'pro').
    """
    plt.clf()
    plt.plotsize(width, height)
    plt.theme(theme)


def _apply_grid_and_axes(
    x_label: str,
    y_label: str,
    x_ticks: list | None = None,
    x_tick_labels: list | None = None,
) -> None:
    """Apply grid lines and axis labels to the current plotext figure.

    Args:
        x_label: Label for the x-axis.
        y_label: Label for the y-axis.
        x_ticks: Optional list of x tick positions.
        x_tick_labels: Optional list of string labels for x ticks.
    """
    plt.xlabel(x_label)
    plt.ylabel(y_label)
    plt.grid(True, True)   # horizontal + vertical grid lines
    if x_ticks is not None and x_tick_labels is not None:
        plt.xticks(x_ticks, x_tick_labels)


# ---------------------------------------------------------------------------
# Chart builders — each returns a plain string (ANSI) for embedding in Rich
# ---------------------------------------------------------------------------

def build_word_count_bar(
    metrics_list: list[dict],
    completed_count: int,
    width: int = LIVE_CHART_WIDTH,
    height: int = LIVE_CHART_HEIGHT,
) -> str:
    """Build a vertical bar chart of output word counts per agent.

    Completed agents show their real word count in their assigned vibrant color;
    pending agents show a zero-height placeholder bar in dim gray.

    Args:
        metrics_list: Accumulated per-agent metric dicts (may be partial).
        completed_count: Number of agents that have finished.
        width: Plot canvas width in characters.
        height: Plot canvas height in characters.

    Returns:
        str: ANSI-encoded plotext chart string.
    """
    _reset_plot(width, height)
    plt.title("Output Word Count per Agent")

    # Pad metrics to always have 3 entries
    padded = (metrics_list + [{} for _ in range(3)])[:3]

    values = []
    colors = []
    for i, m in enumerate(padded):
        if i < completed_count and m:
            values.append(max(m.get("word_count", 0), 1))
            colors.append(AGENT_PLT_COLORS[i])
        else:
            values.append(0)
            colors.append("gray")

    plt.bar(AGENT_LABELS, values, color=colors, width=0.6)
    _apply_grid_and_axes(
        x_label="Agent",
        y_label="Words",
        x_ticks=[1, 2, 3],
        x_tick_labels=AGENT_LABELS,
    )
    return plt.build()


def build_timing_line(
    metrics_list: list[dict],
    completed_count: int,
    width: int = LIVE_CHART_WIDTH,
    height: int = LIVE_CHART_HEIGHT,
) -> str:
    """Build a line + scatter chart of processing time per completed stage.

    Each completed data point is plotted as a scatter dot in its agent color,
    connected by a braille line in white for clarity.

    Args:
        metrics_list: Accumulated per-agent metric dicts (may be partial).
        completed_count: Number of agents that have finished.
        width: Plot canvas width in characters.
        height: Plot canvas height in characters.

    Returns:
        str: ANSI-encoded plotext chart string.
    """
    _reset_plot(width, height)
    plt.title("Processing Time per Stage (s)")

    if completed_count == 0:
        # Nothing to show yet — draw an empty labelled frame
        plt.plot([0, 3], [0, 0], color="gray", marker="dot")
        _apply_grid_and_axes(
            x_label="Stage",
            y_label="Seconds",
            x_ticks=[1, 2, 3],
            x_tick_labels=AGENT_LABELS,
        )
        return plt.build()

    x_vals = list(range(1, completed_count + 1))
    y_vals = [m["elapsed_seconds"] for m in metrics_list[:completed_count]]

    # Connecting line in white
    if len(x_vals) >= 2:
        plt.plot(x_vals, y_vals, color="white", marker="braille")

    # Per-agent colored scatter points
    for i, (x, y) in enumerate(zip(x_vals, y_vals)):
        plt.scatter([x], [y], color=AGENT_PLT_COLORS[i], marker="dot")

    _apply_grid_and_axes(
        x_label="Stage",
        y_label="Seconds",
        x_ticks=[1, 2, 3],
        x_tick_labels=AGENT_LABELS,
    )
    return plt.build()


def build_throughput_bar(
    metrics_list: list[dict],
    completed_count: int,
    width: int = LIVE_CHART_WIDTH,
    height: int = LIVE_CHART_HEIGHT,
) -> str:
    """Build a horizontal bar chart of words-per-second throughput per agent.

    Args:
        metrics_list: Accumulated per-agent metric dicts (may be partial).
        completed_count: Number of agents that have finished.
        width: Plot canvas width in characters.
        height: Plot canvas height in characters.

    Returns:
        str: ANSI-encoded plotext chart string.
    """
    _reset_plot(width, height)
    plt.title("Throughput: Words / Second")

    padded = (metrics_list + [{} for _ in range(3)])[:3]

    values = []
    colors = []
    for i, m in enumerate(padded):
        if i < completed_count and m:
            elapsed = m.get("elapsed_seconds", 0) or 0.001
            wps = round(m.get("word_count", 0) / elapsed, 2)
            values.append(max(wps, 0.01))
            colors.append(AGENT_PLT_COLORS[i])
        else:
            values.append(0)
            colors.append("gray")

    plt.bar(AGENT_LABELS, values, color=colors, orientation="horizontal", width=0.5)
    _apply_grid_and_axes(x_label="Words / s", y_label="Agent")
    return plt.build()


def build_chars_bar(
    metrics_list: list[dict],
    completed_count: int,
    width: int = FINAL_CHART_WIDTH,
    height: int = FINAL_CHART_HEIGHT,
) -> str:
    """Build a vertical bar chart of output character counts per agent (final view).

    Args:
        metrics_list: Full per-agent metric dicts (3 entries expected).
        completed_count: Number of agents that have finished.
        width: Plot canvas width in characters.
        height: Plot canvas height in characters.

    Returns:
        str: ANSI-encoded plotext chart string.
    """
    _reset_plot(width, height)
    plt.title("Output Character Count per Agent")

    padded = (metrics_list + [{} for _ in range(3)])[:3]
    values = []
    colors = []
    for i, m in enumerate(padded):
        if i < completed_count and m:
            values.append(max(m.get("char_count", 0), 1))
            colors.append(AGENT_PLT_COLORS[i])
        else:
            values.append(0)
            colors.append("gray")

    plt.bar(AGENT_LABELS, values, color=colors, width=0.6)
    _apply_grid_and_axes(
        x_label="Agent",
        y_label="Characters",
        x_ticks=[1, 2, 3],
        x_tick_labels=AGENT_LABELS,
    )
    return plt.build()


# ---------------------------------------------------------------------------
# Rich panel wrapper
# ---------------------------------------------------------------------------

def _chart_panel(
    chart_str: str,
    title: str,
    border_style: str = "bright_black",
    subtitle: str = "",
) -> Panel:
    """Wrap a plotext chart string inside a styled Rich Panel.

    Args:
        chart_str: The raw ANSI plotext output string.
        title: Panel title (supports Rich markup).
        border_style: Rich border color/style string.
        subtitle: Optional panel subtitle shown at the bottom.

    Returns:
        Panel: A Rich Panel containing the chart.
    """
    return Panel(
        Text(chart_str, no_wrap=True, overflow="crop"),
        title=f"[bold]{title}[/bold]",
        subtitle=f"[dim]{subtitle}[/dim]" if subtitle else "",
        border_style=border_style,
        box=box.HEAVY,
        padding=(0, 1),
    )


# ---------------------------------------------------------------------------
# Metrics table
# ---------------------------------------------------------------------------

def _build_metrics_table(metrics_list: list[dict], completed_count: int) -> Panel:
    """Build a Rich table summarising per-agent metrics.

    Args:
        metrics_list: List of metric dicts collected so far.
        completed_count: How many agents have finished.

    Returns:
        Panel: A Rich Panel containing the metrics table.
    """
    table = Table(
        show_header=True,
        header_style="bold white",
        box=box.SIMPLE_HEAVY,
        expand=True,
        show_lines=False,
        padding=(0, 1),
    )
    table.add_column("Agent", style="bold", min_width=22)
    table.add_column("Status", justify="center", min_width=12)
    table.add_column("Time (s)", justify="right", min_width=9)
    table.add_column("Words", justify="right", min_width=7)
    table.add_column("Chars", justify="right", min_width=7)
    table.add_column("Wds/s", justify="right", min_width=7)

    for i, lbl in enumerate(AGENT_LABELS):
        role = AGENT_ORDER[i]
        cfg = AGENT_CONFIG[role]
        c = cfg["color"]
        if i < completed_count and i < len(metrics_list):
            m = metrics_list[i]
            elapsed = m["elapsed_seconds"] or 0.001
            wps = m["word_count"] / elapsed
            status = f"[{c}]✅ Done[/{c}]"
            time_str = f"[{c}]{m['elapsed_seconds']:.2f}[/{c}]"
            words_str = f"[{c}]{m['word_count']}[/{c}]"
            chars_str = f"[{c}]{m['char_count']}[/{c}]"
            wps_str = f"[{c}]{wps:.1f}[/{c}]"
        elif i == completed_count:
            status = "[yellow]⏳ Running[/yellow]"
            time_str = words_str = chars_str = wps_str = "[dim]—[/dim]"
        else:
            status = "[dim]⬜ Pending[/dim]"
            time_str = words_str = chars_str = wps_str = "[dim]—[/dim]"

        table.add_row(
            f"[{c}]{cfg['title']}[/{c}]",
            status, time_str, words_str, chars_str, wps_str,
        )

    return Panel(
        table,
        title="[bold white]📈 Agent Metrics[/bold white]",
        border_style="white",
        box=box.HEAVY,
        padding=(0, 1),
    )


# ---------------------------------------------------------------------------
# Live dashboard builder
# ---------------------------------------------------------------------------

def _build_dashboard(
    task: str,
    metrics_list: list[dict],
    completed_count: int,
    current_agent_name: str,
    elapsed_so_far: float,
    term_width: int = 120,
) -> Layout:
    """Construct the full Rich Layout for the live dashboard.

    The dashboard contains:
      - Header: task description
      - Status: per-agent metrics table
      - Charts: three side-by-side plotext graphs
      - Footer: spinner (running) or completion banner

    Args:
        task: The user task string.
        metrics_list: Accumulated per-agent metrics.
        completed_count: Number of agents that have completed.
        current_agent_name: Display name of the currently running agent.
        elapsed_so_far: Wall-clock seconds elapsed since pipeline start.
        term_width: Terminal width used to size plots.

    Returns:
        Layout: A Rich Layout object ready to be rendered.
    """
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=4),
        Layout(name="status", size=6),
        Layout(name="charts", size=14),
        Layout(name="footer", size=3),
    )

    # --- Header ---
    task_preview = task[:100] + ("…" if len(task) > 100 else "")
    layout["header"].update(
        Panel(
            Align.center(
                Text(f"🤖  Grok Multi-Agent Simulation  ·  {task_preview}", style="bold white"),
            ),
            border_style="bright_magenta",
            box=box.DOUBLE_EDGE,
            padding=(0, 2),
        )
    )

    # --- Status / metrics table ---
    layout["status"].update(_build_metrics_table(metrics_list, completed_count))

    # --- Charts row (3 panels side by side) ---
    # Constrain chart width so 3 panels fit without wrapping
    chart_w = max(30, min(LIVE_CHART_WIDTH, (term_width // 3) - 6))
    chart_h = LIVE_CHART_HEIGHT

    word_chart = build_word_count_bar(metrics_list, completed_count, chart_w, chart_h)
    time_chart = build_timing_line(metrics_list, completed_count, chart_w, chart_h)
    thru_chart = build_throughput_bar(metrics_list, completed_count, chart_w, chart_h)

    layout["charts"].split_row(
        Layout(
            _chart_panel(
                word_chart,
                "[cyan]📊 Word Count[/cyan]",
                border_style="cyan",
                subtitle="words per agent",
            ),
            name="chart_words",
        ),
        Layout(
            _chart_panel(
                time_chart,
                "[yellow]⏱ Timing[/yellow]",
                border_style="yellow",
                subtitle="seconds per stage",
            ),
            name="chart_time",
        ),
        Layout(
            _chart_panel(
                thru_chart,
                "[green]⚡ Throughput[/green]",
                border_style="green",
                subtitle="words / second",
            ),
            name="chart_thru",
        ),
    )

    # --- Footer ---
    if completed_count < 3:
        spinner = Spinner(
            "dots2",
            text=(
                f"[cyan]  Running: [bold]{current_agent_name}[/bold]"
                f"  ·  Stage {completed_count + 1}/3"
                f"  ·  Elapsed: {elapsed_so_far:.1f}s[/cyan]"
            ),
        )
        layout["footer"].update(
            Panel(spinner, border_style="dim cyan", box=box.SIMPLE)
        )
    else:
        layout["footer"].update(
            Panel(
                Align.center(
                    Text(
                        f"✅  All 3 agents complete  ·  Total: {elapsed_so_far:.2f}s",
                        style="bold bright_green",
                    )
                ),
                border_style="bright_green",
                box=box.SIMPLE,
            )
        )

    return layout


# ---------------------------------------------------------------------------
# Output panels (printed after live display ends)
# ---------------------------------------------------------------------------

def display_header(task: str) -> None:
    """Display the simulation header with the task description.

    Args:
        task: The user task being processed.
    """
    console.print()
    console.print(Rule("[bold bright_magenta]🤖 Grok Multi-Agent Simulation[/bold bright_magenta]", style="bright_magenta"))
    console.print()
    console.print(
        Panel(
            Text(task, style="bold white", justify="center"),
            title="[bold blue]📋 Task[/bold blue]",
            border_style="blue",
            box=box.DOUBLE_EDGE,
            padding=(1, 2),
        )
    )
    console.print()


def display_agent_output(agent_role: str, content: str) -> None:
    """Display a single agent's output in a styled rich panel.

    Args:
        agent_role: The agent's role key ('researcher', 'analyst', 'synthesizer').
        content: The agent's response text.
    """
    cfg = AGENT_CONFIG.get(agent_role, {
        "title": agent_role.title(),
        "border_style": "white",
        "title_style": "bold white",
    })
    console.print(
        Panel(
            content,
            title=f"[{cfg['title_style']}]{cfg['title']}[/{cfg['title_style']}]",
            border_style=cfg["border_style"],
            box=box.HEAVY,
            padding=(1, 2),
        )
    )
    console.print()


def display_final_charts(metrics_list: list[dict]) -> None:
    """Render and print the final enhanced static charts after pipeline completion.

    Displays four charts in two rows:
      Row 1: Word count bar  |  Processing time line
      Row 2: Character count bar  |  Throughput bar

    Args:
        metrics_list: List of per-agent metric dicts (3 entries expected).
    """
    term_width = console.width or 120
    fw = max(44, min(FINAL_CHART_WIDTH, (term_width // 2) - 8))
    fh = FINAL_CHART_HEIGHT
    n = len(metrics_list)

    # Row 1 charts
    word_str = build_word_count_bar(metrics_list, n, fw, fh)
    time_str = build_timing_line(metrics_list, n, fw, fh)

    # Row 2 charts
    char_str = build_chars_bar(metrics_list, n, fw, fh)
    thru_str = build_throughput_bar(metrics_list, n, fw, fh)

    console.print()
    console.print(Rule("[bold blue]📊 Final Performance Dashboard[/bold blue]", style="blue"))
    console.print()

    # Row 1
    console.print(
        Columns([
            _chart_panel(
                word_str,
                "[cyan]📊 Word Count by Agent[/cyan]",
                border_style="cyan",
                subtitle="total words in response",
            ),
            _chart_panel(
                time_str,
                "[yellow]⏱ Processing Time (s)[/yellow]",
                border_style="yellow",
                subtitle="wall-clock seconds per stage",
            ),
        ], equal=True, expand=True)
    )
    console.print()

    # Row 2
    console.print(
        Columns([
            _chart_panel(
                char_str,
                "[magenta]🔡 Character Count by Agent[/magenta]",
                border_style="magenta",
                subtitle="total characters in response",
            ),
            _chart_panel(
                thru_str,
                "[green]⚡ Throughput (Words/s)[/green]",
                border_style="green",
                subtitle="output generation speed",
            ),
        ], equal=True, expand=True)
    )
    console.print()

    # Summary stats table
    table = Table(
        title="[bold white]🏆 Agent Performance Summary[/bold white]",
        box=box.HEAVY,
        show_lines=True,
        header_style="bold white",
        border_style="white",
    )
    table.add_column("Agent", style="bold", min_width=22)
    table.add_column("Time (s)", justify="right", min_width=9)
    table.add_column("Words", justify="right", min_width=7)
    table.add_column("Chars", justify="right", min_width=7)
    table.add_column("Words/s", justify="right", min_width=8)
    table.add_column("Chars/s", justify="right", min_width=8)

    for m in metrics_list:
        role = m["role"]
        cfg = AGENT_CONFIG[role]
        c = cfg["color"]
        elapsed = m["elapsed_seconds"] or 0.001
        wps = m["word_count"] / elapsed
        cps = m["char_count"] / elapsed
        table.add_row(
            f"[{c}]{cfg['title']}[/{c}]",
            f"[{c}]{m['elapsed_seconds']:.2f}[/{c}]",
            f"[{c}]{m['word_count']}[/{c}]",
            f"[{c}]{m['char_count']}[/{c}]",
            f"[{c}]{wps:.1f}[/{c}]",
            f"[{c}]{cps:.0f}[/{c}]",
        )
    console.print(Align.center(table))
    console.print()


def display_footer(elapsed: float, log_path: str) -> None:
    """Display the simulation completion footer.

    Args:
        elapsed: Total elapsed time in seconds.
        log_path: Path to the saved run log file.
    """
    console.print(Rule("[bold bright_green]✅ Simulation Complete[/bold bright_green]", style="bright_green"))
    console.print(
        f"\n[dim]⏱  Total elapsed: [bold]{elapsed:.2f}s[/bold]  ·  "
        f"📁 Log saved: [bold]{log_path}[/bold][/dim]\n"
    )


# ---------------------------------------------------------------------------
# Log persistence
# ---------------------------------------------------------------------------

def load_existing_log(log_path: str) -> list:
    """Load existing run log entries from the JSON log file.

    Args:
        log_path: Path to the run_log.json file.

    Returns:
        list: Existing log entries, or empty list if file doesn't exist.
    """
    if os.path.exists(log_path):
        try:
            with open(log_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except (json.JSONDecodeError, IOError):
            logger.warning("Could not read existing log file; starting fresh.")
    return []


def save_run_log(results: dict, elapsed: float, log_path: str) -> None:
    """Persist the session results to the run_log.json file.

    Appends the current run to any existing log entries, including per-agent
    metrics for later analysis.

    Args:
        results: The pipeline results dictionary from the orchestrator.
        elapsed: Total elapsed time in seconds.
        log_path: Path to the run_log.json file.
    """
    existing_entries = load_existing_log(log_path)

    metrics_by_role = {m["role"]: m for m in results.get("metrics", [])}

    log_entry = {
        "session_id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(elapsed, 2),
        "task": results.get("task", ""),
        "agents": {
            role: {
                "role": role,
                "output": results.get(role, ""),
                "metrics": metrics_by_role.get(role, {}),
            }
            for role in AGENT_ORDER
        },
    }

    existing_entries.append(log_entry)

    try:
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(existing_entries, f, indent=2, ensure_ascii=False)
        logger.info("Run log saved to: %s", log_path)
    except IOError as exc:
        logger.error("Failed to save run log: %s", exc)


# ---------------------------------------------------------------------------
# Main simulation runner
# ---------------------------------------------------------------------------

def run_simulation(task: str) -> None:
    """Execute the full multi-agent simulation for the given task.

    Runs the Researcher → Analyst → Synthesizer pipeline with a live Rich
    dashboard showing three enhanced plotext graphs (word count, timing,
    throughput), then prints full agent outputs and a four-chart final
    performance dashboard.

    Args:
        task: The user's task or question to process.
    """
    display_header(task)

    console.print("[dim]Initializing agents…[/dim]")
    orchestrator = AgentOrchestrator()
    console.print("[dim]Agents ready. Starting live dashboard…[/dim]\n")

    term_width = console.width or 120
    metrics_list: list[dict] = []
    completed_count = 0
    current_agent_name = AGENT_LABELS[0]
    start_time = time.perf_counter()
    results: dict = {"task": task, "metrics": []}

    # Suppress info logs during live display to keep the dashboard clean
    logging.disable(logging.INFO)

    try:
        with Live(
            _build_dashboard(task, metrics_list, completed_count, current_agent_name,
                             0.0, term_width),
            console=console,
            refresh_per_second=4,
            screen=False,
            transient=True,
        ) as live:
            for event in orchestrator.run_pipeline_streaming(task):
                elapsed = time.perf_counter() - start_time

                if event["type"] == "start":
                    current_agent_name = event["agent_name"]
                    live.update(
                        _build_dashboard(task, metrics_list, completed_count,
                                         current_agent_name, elapsed, term_width)
                    )

                elif event["type"] == "done":
                    metrics_list.append(event["metrics"])
                    completed_count += 1
                    results[event["role"]] = event["output"]
                    results["metrics"] = list(metrics_list)

                    if completed_count < 3:
                        current_agent_name = AGENT_LABELS[completed_count]

                    live.update(
                        _build_dashboard(task, metrics_list, completed_count,
                                         current_agent_name,
                                         time.perf_counter() - start_time,
                                         term_width)
                    )

    finally:
        logging.disable(logging.NOTSET)

    elapsed_total = time.perf_counter() - start_time

    # Print full agent outputs
    console.print(Rule("[bold white]📝 Agent Outputs[/bold white]", style="white"))
    console.print()
    for role in AGENT_ORDER:
        display_agent_output(role, results.get(role, ""))

    # Print final enhanced charts
    display_final_charts(metrics_list)

    # Save log
    save_run_log(results, elapsed_total, LOG_FILE)

    # Footer
    display_footer(elapsed_total, LOG_FILE)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        argparse.Namespace: Parsed arguments with 'task' attribute.
    """
    parser = argparse.ArgumentParser(
        description="Grok Multi-Agent Simulation Runner — Enhanced CLI Dashboard",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python sim.py
  python sim.py --task "What are the implications of multi-agent AI systems in financial trading?"
  python sim.py --task "Explain the impact of quantum computing on cryptography"
        """,
    )
    parser.add_argument(
        "--task",
        type=str,
        default=DEFAULT_TASK,
        help=f'The task or question to process (default: "{DEFAULT_TASK}")',
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    try:
        run_simulation(args.task)
    except KeyboardInterrupt:
        console.print("\n[yellow]Simulation interrupted by user.[/yellow]")
        sys.exit(0)
    except Exception as exc:
        console.print(f"\n[bold red]Error:[/bold red] {exc}")
        logger.exception("Simulation failed with unexpected error.")
        sys.exit(1)
