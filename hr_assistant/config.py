"""All settings for the app live here, in one place."""

import os
from dotenv import load_dotenv

load_dotenv()


## ENV VAR / SECRET

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
JINA_API_KEY = os.getenv("JINA_API_KEY")
LLMGATEWAY_API_KEY = os.getenv("LLMGATEWAY_API_KEY")
JUDGE_GROQ_API_KEY = os.getenv("JUDGE_GROQ_API_KEY")

# GUARD MODEL
GUARD_MODEL_NAME = "openai/gpt-oss-safeguard-20b"

# JUDGE MODEL
JUDGE_MODEL_NAME = "openai/gpt-oss-20b"

# TRACING
LANGSMITH_TRACING = os.getenv("LANGSMITH_TRACING", "false")
LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY")
LANGSMITH_PROJECT = os.getenv("LANGSMITH_PROJECT")



## DEFINE PATH - DATA / VECTOR STORE

DATA_FILE_PATH = os.path.join("data", "hr_policy.txt")

##vector stores(3 types)
# 1. IN MEMORY
# 2. persistent memory - vectors 100gb - ingestion
# 3. cloud memory

# Qdrant cloud vector db

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
QDRANT_COLLECTION_NAME = os.getenv("QDRANT_COLLECTION_NAME", "hr_policy")

##MODELS
# LLM AND EMBEDDING MODEL 

LLM_MODEL_NAME = "gpt-oss-20b"

EMBEDDING_MODEL_NAME = "jina-embeddings-v2-base-en"

## CHUNK / TEXT SPLITTING config(menu=)

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


# RETRIEVAL RESULTS
TOP_K_RESULTS = 3


##SYSTEM INSTRUCTIONS

SYSTEM_PROMPT = (
        "You are a friendly HR assistant working for Acme Crop."
        "Always use the search_hr_policy tool to look up facts before answering."
        "If the answer isn't in the search results, say you don't know instead of guessing."
)

def check_api_keys() -> None:
    """Stop early with a clear message if a required API key is missing."""

    if not GROQ_API_KEY:
        raise ValueError("Missing GROQ_API_KEY. Please add it to your .env file.")

    if not LLMGATEWAY_API_KEY:
        raise ValueError("Missing LLMGATEWAY_API_KEY. Please add it to your .env file.")

    if not JINA_API_KEY:
        raise ValueError("Missing JINA_API_KEY. Please add it to your .env file.")
