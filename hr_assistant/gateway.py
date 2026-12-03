"""Step 6b : Handles connection to LLM Gateway."""

from langchain_openai import ChatOpenAI

from hr_assistant import config


def create_gateway_llm(model: str, temperature: float = 0):
    """Create an LLM client using LLM Gateway."""

    return ChatOpenAI(
        model=model,
        temperature=temperature,
        api_key=config.LLMGATEWAY_API_KEY,
        base_url="https://api.llmgateway.io/v1"
    )