"""Agent Orchestrator for the grok-multiagent-sim project.

Manages the lifecycle and sequential communication between three specialized agents:
- Researcher: Gathers facts and relevant information
- Analyst: Identifies patterns and insights
- Synthesizer: Produces the final integrated answer

Each agent call yields a metrics dict containing timing and output statistics
so the simulation runner can render live graphs.
"""

import logging
import sys
import time
from typing import Generator, Optional
from openai import OpenAI
import config

logger = logging.getLogger(__name__)


class Agent:
    """Represents a single specialized agent in the pipeline."""

    def __init__(self, name: str, role: str, system_prompt: str):
        """Initialize an Agent.

        Args:
            name: Human-readable agent name (e.g., 'Researcher').
            role: Short role identifier (e.g., 'researcher').
            system_prompt: The system-level instruction defining agent behavior.
        """
        self.name = name
        self.role = role
        self.system_prompt = system_prompt

    def __repr__(self) -> str:
        """Return string representation of the Agent."""
        return f"Agent(name={self.name!r}, role={self.role!r})"


class AgentOrchestrator:
    """Orchestrates the sequential multi-agent pipeline.

    Manages three agents (Researcher → Analyst → Synthesizer) and coordinates
    their interactions via the OpenRouter API using the specified Grok model.
    """

    def __init__(self):
        """Initialize the AgentOrchestrator with OpenAI client and agents."""
        self.client = OpenAI(
            api_key=config.OPENROUTER_API_KEY,
            base_url=config.OPENROUTER_BASE_URL,
        )
        self.model = config.MODEL_NAME

        # Define the three specialized agents
        self.researcher = Agent(
            name="Researcher",
            role="researcher",
            system_prompt=config.RESEARCHER_SYSTEM_PROMPT,
        )
        self.analyst = Agent(
            name="Analyst",
            role="analyst",
            system_prompt=config.ANALYST_SYSTEM_PROMPT,
        )
        self.synthesizer = Agent(
            name="Synthesizer",
            role="synthesizer",
            system_prompt=config.SYNTHESIZER_SYSTEM_PROMPT,
        )

        self.agents = [self.researcher, self.analyst, self.synthesizer]
        logger.info("AgentOrchestrator initialized with model: %s", self.model)

    def _call_agent(self, agent: Agent, user_message: str) -> tuple[str, dict]:
        """Call the OpenRouter API for a specific agent and collect metrics.

        Args:
            agent: The Agent instance to invoke.
            user_message: The user/context message to send to the agent.

        Returns:
            tuple[str, dict]: A tuple of (response_content, metrics_dict).
                metrics_dict contains:
                    - agent_name (str): Display name of the agent.
                    - role (str): Role key of the agent.
                    - elapsed_seconds (float): Wall-clock time for the API call.
                    - char_count (int): Number of characters in the response.
                    - word_count (int): Approximate word count of the response.
                    - prompt_chars (int): Number of characters in the prompt.

        Raises:
            RuntimeError: If the API call fails or returns an empty response.
        """
        logger.info("Calling agent: %s", agent.name)
        t_start = time.perf_counter()
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": agent.system_prompt},
                    {"role": "user", "content": user_message},
                ],
                max_tokens=1024,
                temperature=0.7,
            )
            elapsed = time.perf_counter() - t_start
            content = response.choices[0].message.content
            if not content:
                raise RuntimeError(f"Agent '{agent.name}' returned an empty response.")

            metrics = {
                "agent_name": agent.name,
                "role": agent.role,
                "elapsed_seconds": round(elapsed, 2),
                "char_count": len(content),
                "word_count": len(content.split()),
                "prompt_chars": len(user_message),
            }
            logger.info(
                "Agent %s responded in %.2fs (%d chars, %d words).",
                agent.name, elapsed, metrics["char_count"], metrics["word_count"],
            )
            return content, metrics
        except Exception as exc:
            logger.error("Error calling agent '%s': %s", agent.name, exc)
            raise RuntimeError(f"Agent '{agent.name}' failed: {exc}") from exc

    def run_pipeline(self, task: str) -> dict:
        """Execute the full sequential agent pipeline for a given task.

        The pipeline runs in order:
        1. Researcher gathers facts about the task.
        2. Analyst identifies patterns from the research.
        3. Synthesizer produces the final answer from research + analysis.

        Args:
            task: The user's task or question to process.

        Returns:
            dict: A dictionary with keys 'task', 'researcher', 'analyst', 'synthesizer',
                  each containing the respective agent's output, plus 'metrics' key
                  holding a list of per-agent metric dicts.
        """
        logger.info("Starting pipeline for task: %s", task[:80])
        results = {"task": task, "metrics": []}

        # Stage 1: Researcher
        researcher_prompt = f"Task: {task}\n\nPlease research and gather comprehensive facts about this topic."
        results["researcher"], m1 = self._call_agent(self.researcher, researcher_prompt)
        results["metrics"].append(m1)

        # Stage 2: Analyst — receives the research output as context
        analyst_prompt = (
            f"Original Task: {task}\n\n"
            f"Research Findings:\n{results['researcher']}\n\n"
            "Based on the research above, please identify key patterns, trends, risks, and opportunities."
        )
        results["analyst"], m2 = self._call_agent(self.analyst, analyst_prompt)
        results["metrics"].append(m2)

        # Stage 3: Synthesizer — receives both research and analysis
        synthesizer_prompt = (
            f"Original Task: {task}\n\n"
            f"Research Findings:\n{results['researcher']}\n\n"
            f"Analytical Insights:\n{results['analyst']}\n\n"
            "Please synthesize the above into a clear, comprehensive final answer with actionable conclusions."
        )
        results["synthesizer"], m3 = self._call_agent(self.synthesizer, synthesizer_prompt)
        results["metrics"].append(m3)

        logger.info("Pipeline completed successfully for task: %s", task[:80])
        return results

    def run_pipeline_streaming(self, task: str) -> Generator[dict, None, None]:
        """Execute the pipeline stage-by-stage, yielding progress events.

        Yields one event dict per stage with keys:
            - type: 'start' | 'done'
            - stage_index: 0-based index of the stage (0=Researcher, 1=Analyst, 2=Synthesizer)
            - role: agent role key
            - agent_name: display name
            - output: (only on 'done') the agent's response text
            - metrics: (only on 'done') the metrics dict for this stage
            - results_so_far: (only on 'done') partial results dict accumulated so far

        Args:
            task: The user's task or question to process.

        Yields:
            dict: Progress event dictionaries as described above.
        """
        results: dict = {"task": task, "metrics": []}

        # We build prompts lazily so each stage can use previous outputs
        def get_prompt(index: int) -> str:
            """Build the prompt for a given stage index using accumulated results."""
            if index == 0:
                return f"Task: {task}\n\nPlease research and gather comprehensive facts about this topic."
            elif index == 1:
                return (
                    f"Original Task: {task}\n\n"
                    f"Research Findings:\n{results['researcher']}\n\n"
                    "Based on the research above, please identify key patterns, trends, risks, and opportunities."
                )
            else:
                return (
                    f"Original Task: {task}\n\n"
                    f"Research Findings:\n{results['researcher']}\n\n"
                    f"Analytical Insights:\n{results['analyst']}\n\n"
                    "Please synthesize the above into a clear, comprehensive final answer with actionable conclusions."
                )

        agent_sequence = [
            (0, self.researcher, "researcher"),
            (1, self.analyst, "analyst"),
            (2, self.synthesizer, "synthesizer"),
        ]

        for idx, agent, role_key in agent_sequence:
            yield {"type": "start", "stage_index": idx, "role": role_key, "agent_name": agent.name}

            prompt = get_prompt(idx)
            output, metrics = self._call_agent(agent, prompt)
            results[role_key] = output
            results["metrics"].append(metrics)

            yield {
                "type": "done",
                "stage_index": idx,
                "role": role_key,
                "agent_name": agent.name,
                "output": output,
                "metrics": metrics,
                "results_so_far": dict(results),
            }
