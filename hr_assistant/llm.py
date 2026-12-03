"""Step 6: connect to the LLM (the "brain" of the assistant)"""

"""Initializes the LLM used by the HR assistant."""

from hr_assistant import config
from hr_assistant.gateway import create_gateway_llm
from hr_assistant.logger import get_logger

logger = get_logger(__name__)


def get_llm():
    """Return the configured LLM for the HR assistant."""

    logger.info(
        "Initializing LLM '%s' through LLM Gateway",
        config.LLM_MODEL_NAME
    )

    return create_gateway_llm(
        model=config.LLM_MODEL_NAME,
        temperature=0
    )