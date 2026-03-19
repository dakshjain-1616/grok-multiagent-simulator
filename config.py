"""Configuration module for the grok-multiagent-sim project.

Loads OpenRouter API settings and model configuration from environment variables
sourced from a .env file.
"""

import os
import logging
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def get_api_key() -> str:
    """Retrieve the OpenRouter API key from environment variables.

    Returns:
        str: The OpenRouter API key.

    Raises:
        ValueError: If the API key is not set.
    """
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    if not api_key:
        raise ValueError(
            "OPENROUTER_API_KEY is not set. Please add it to your .env file."
        )
    return api_key


def get_base_url() -> str:
    """Retrieve the OpenRouter base URL from environment variables.

    Returns:
        str: The OpenRouter API base URL.
    """
    return os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")


def get_model_name() -> str:
    """Retrieve the model name from environment variables.

    Returns:
        str: The model identifier to use for API calls.
    """
    return os.getenv("MODEL_NAME", "x-ai/grok-4.20-multi-agent-beta")


# Exported configuration constants
OPENROUTER_API_KEY: str = get_api_key()
OPENROUTER_BASE_URL: str = get_base_url()
MODEL_NAME: str = get_model_name()

# Agent system prompts
RESEARCHER_SYSTEM_PROMPT = (
    "You are a Researcher agent. Your role is to gather comprehensive, accurate facts "
    "and relevant information about the given topic. Focus on key data points, historical "
    "context, current state, and notable examples. Be thorough and factual."
)

ANALYST_SYSTEM_PROMPT = (
    "You are an Analyst agent. Your role is to identify patterns, trends, risks, and "
    "opportunities in the research provided. Analyze the information critically, highlight "
    "correlations, potential impacts, and underlying dynamics. Be analytical and insightful."
)

SYNTHESIZER_SYSTEM_PROMPT = (
    "You are a Synthesizer agent. Your role is to produce a clear, well-structured final "
    "answer by integrating the research facts and analytical insights. Provide actionable "
    "conclusions, a balanced perspective, and a concise summary. Be coherent and comprehensive."
)

if __name__ == "__main__":
    logger.info("Configuration loaded successfully.")
    logger.info("Model: %s", MODEL_NAME)
    logger.info("Base URL: %s", OPENROUTER_BASE_URL)
    logger.info("API Key: %s...%s", OPENROUTER_API_KEY[:8], OPENROUTER_API_KEY[-4:])
