# 05. LLM Gateway (LLM Routing + Multiple Groq Credentials)

**Gateway:** [LLMGateway.io](https://llmgateway.io)  
**Branch:** `feature/llm-gateway` (built on top of the Qdrant Cloud implementation)

## What is an LLM gateway?

Until now, `llm.py` called Groq directly:

```python
ChatGroq(model="openai/gpt-oss-20b", ...)
```

This meant our application communicated directly with Groq using its API key. If we wanted to change providers, manage multiple credentials, or introduce gateway-level routing, we would need to handle more of that logic ourselves.

An LLM gateway sits between our application and the LLM provider:

```text
Before:  Our app  ---------------->  Groq directly

After:   Our app  ---->  LLM Gateway  ---->  Groq
```

LLMGateway.io provides an OpenAI-compatible API endpoint. This allows us to use LangChain's `ChatOpenAI` class instead of `ChatGroq`, while the gateway handles communication with the configured provider.

Our application uses `LLMGATEWAY_API_KEY` to authenticate with the gateway. The actual Groq provider credentials are stored in the LLM Gateway dashboard rather than being passed directly to the main LLM client.

## What we implemented

We implemented the following:

1. **Gateway-based LLM calls** - the main HR assistant LLM now communicates through LLMGateway.io instead of calling Groq directly.
2. **Multiple Groq credentials** - configured two separate Groq API keys in the gateway dashboard, named `groq-primary` and `groq-backup`.
3. **Modular integration** - separated gateway-specific connection logic into its own `gateway.py` module.
4. **LangChain compatibility** - retained `ChatOpenAI`, which supports the `.invoke()` and `.bind_tools()` operations required by our application.

## How our implementation works

```text
                         LLM Gateway
                              |
Our App ---> llm.py ---> gateway.py
                              |
                     LLMGateway API
                              |
                       Groq Provider
                              |
                 +------------+------------+
                 |                         |
            groq-primary              groq-backup
                 |                         |
             Groq API                  Groq API
```

The two Groq credentials are configured in the gateway dashboard.

**Important distinction:** This is not implemented in the same way as Portkey's explicit fallback configuration. We do not define a `config.targets` array or specify a primary and fallback target in our Python code. Credential selection and routing are handled by LLMGateway.io according to its own gateway configuration and behavior.

## Files changed

| File | What changed |
|---|---|
| `hr_assistant/gateway.py` | New file. Contains `create_gateway_llm()`, which creates a `ChatOpenAI` client pointed at the LLM Gateway API endpoint. |
| `hr_assistant/llm.py` | `get_llm()` now delegates gateway client creation to `create_gateway_llm()`. |
| `hr_assistant/config.py` | Added `LLMGATEWAY_API_KEY` and changed the main model name to `gpt-oss-20b`. The existing `GROQ_API_KEY` remains necessary for guardrails. |
| `.env` / `.env.example` | Added `LLMGATEWAY_API_KEY`. |
| `requirements.txt` | Added `langchain-openai`. |

### 1. gateway.py

The gateway-specific implementation is isolated in this module:

```python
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
```

### 2. llm.py

The application-level LLM initialization remains separate:

```python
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
```

This separation keeps gateway connection details out of the application's main LLM initialization logic.

## How LLM Gateway differs from Portkey

Although both products act as LLM gateways, their integration approaches are different.

| Feature | Portkey tutorial | Our LLM Gateway integration |
|---|---|---|
| API interface | OpenAI-compatible | OpenAI-compatible |
| LangChain client | `ChatOpenAI` | `ChatOpenAI` |
| Provider credentials | Stored as named slugs | Stored as provider keys in the dashboard |
| Explicit fallback configuration | `config.targets` | Not configured in our Python code |
| Routing | Defined through Portkey configuration | Managed through LLM Gateway |
| Gateway authentication | `PORTKEY_API_KEY` | `LLMGATEWAY_API_KEY` |

Portkey's tutorial explicitly defines a primary target and a fallback target. Our implementation does not reproduce that configuration. We use LLM Gateway's own provider credential management and routing behavior instead.

Therefore, we should not assume that the two systems have identical fallback behavior.

## Why we did not remove GROQ_API_KEY

The main HR assistant LLM now uses LLM Gateway, but `guardrails.py` still calls Groq directly.

It uses the safeguard model:

```python
openai/gpt-oss-safeguard-20b
```

We deliberately kept this unchanged to limit the scope of the integration.

Consequently:

- `LLMGATEWAY_API_KEY` authenticates the main LLM connection.
- `GROQ_API_KEY` continues to authenticate the guardrails model.
- The main LLM's Groq credentials are managed separately through the gateway dashboard.

## Verified working

### 1. Gateway connection

Successfully invoked the main LLM through LLM Gateway:

```powershell
python -c "from hr_assistant.llm import get_llm; print(get_llm().invoke('Reply with exactly: Gateway connection successful'))"
```

Received:

```text
Gateway connection successful
```

The response metadata identified the routed model as:

```text
model_name='groq/gpt-oss-20b'
```

This confirmed that the request reached Groq through the gateway.

### 2. Tool calling

Tested `bind_tools()` using a sample structured tool.

The gateway-routed model successfully returned a tool call with the expected tool name and arguments.

This was important because our HR assistant uses an agent that depends on tool-calling functionality.

### 3. Full application, end to end

Ran the Streamlit application and tested HR policy questions.

The application successfully:

- Connected to the existing Qdrant Cloud collection.
- Retrieved relevant document chunks.
- Passed the retrieved context to the gateway-routed LLM.
- Generated relevant answers to HR policy questions.
- Continued using the existing guardrails.

The existing Qdrant collection was reused rather than re-embedding and uploading the documents.

### 4. Secondary Groq credential

Temporarily deactivated the primary Groq credential in the LLM Gateway dashboard while keeping the secondary credential active.

Then invoked the application through the gateway again.

The request succeeded using the available secondary credential.

This confirmed that the secondary Groq API key was correctly configured and independently capable of serving requests through LLM Gateway.

**Important limitation:** This test confirms that the secondary credential works when the primary is unavailable. It does not, by itself, establish that an in-flight request automatically retries against the secondary credential after a runtime failure of the primary. That specific automatic failover behavior has not yet been independently verified.

## Current implementation status

| Component | Status |
|---|---|
| LLM Gateway connection | Verified |
| Primary Groq credential | Configured and tested |
| Secondary Groq credential | Configured and tested |
| LangChain `ChatOpenAI` integration | Verified |
| Tool calling | Verified |
| Full RAG application | Verified |
| Qdrant Cloud integration | Working |
| Automatic runtime failover | Not yet independently verified |
| Guardrails through gateway | Not implemented |

## Possible future improvements

1. Verify automatic credential failover during an actual runtime provider failure.
2. Consider routing the guardrails model through LLM Gateway as well.
3. Explore gateway observability and request-level routing information.
4. Investigate retries, timeouts, caching, and other gateway features if they become necessary.

The purpose of this implementation was to introduce gateway-based LLM communication and multiple provider credentials without unnecessarily changing the existing RAG architecture.
