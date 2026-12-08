# HR Policy RAG Assistant

An interactive question-answering assistant for the Acme Corp demo employee handbook. The application uses retrieval-augmented generation (RAG) to find relevant sections of the HR policy before generating an answer, rather than asking the language model to answer from general knowledge.

The project provides:

- A Streamlit chat interface for interactive questions.
- A command-line demo with example HR questions.
- A reusable RAG pipeline split into small Python modules.
- A Qdrant Cloud vector index that is built once and reused on later runs.
- Per-run application logs, with optional LangSmith tracing for agent activity.
- A bundled sample policy covering leave, remote work, probation, notice periods, reimbursements, conduct, holidays, and the exit process.
- **Input and output guardrails** to detect prompt injection and policy violations.
- **LLM Gateway integration** for multi-provider routing and credential management.
- **LangSmith evaluation framework** for correctness and groundedness scoring.
- **Docker and Docker Compose** support for containerized deployment.
- **CI/CD pipeline** with GitHub Actions → Amazon ECR → EC2.

> **Important:** This repository contains a demo policy document. It is not a substitute for official HR guidance, an employment contract, or legal advice.

## How it works

The assistant follows this flow when it starts:

1. Load `data/hr_policy.txt`.
2. Split the policy into overlapping text chunks.
3. Generate Jina embeddings for the chunks.
4. Upload embeddings to a Qdrant Cloud collection, or connect to the existing collection if it is already present.
5. Create a retriever that returns the three most relevant chunks for a question.
6. Expose the retriever as the `search_hr_policy` LangChain tool.
7. Ask the LLM (via LLM Gateway) to use that tool before answering.
8. Run input guardrails on the user question before the agent sees it.
9. Run output guardrails on the agent's answer before showing it to the user.
10. Write application events to a dated local log file. If LangSmith tracing is enabled, LangChain also records agent and model activity in the configured LangSmith project.

The system prompt instructs the assistant to say that it does not know when the answer is not present in the retrieved policy content.

## Architecture

```
data/hr_policy.txt
        |
        v
document_loader.py -> splitter.py -> embeddings.py -> vector_store.py (Qdrant Cloud)
                                                            |
                                                            v
                                                       Qdrant collection
                                                            |
                                                            v
question -> retriever -> search_hr_policy tool -> LLM Gateway -> LLM -> answer
                                                            |
                                    +-----------------------+
                                    |
                          input_guard -> output_guard
                                    |
                          app.py (Streamlit) / main.py (CLI)

                   logger.py -> console + logs/YYYY-MM-DD/
               tracing.py -> optional LangSmith project
```

### Project structure

```
.
├── app.py                      # Streamlit chat application
├── main.py                     # CLI demo with sample questions
├── evaluate.py                 # CLI entry point for LangSmith evaluation
├── requirements.txt            # Python dependencies
├── .env                        # Local API keys; do not commit
├── .env.example                # Template for required environment variables
├── .gitignore                  # Ignored files (secrets, logs, venv, etc.)
├── .dockerignore               # Files excluded from Docker build context
├── Dockerfile                  # Container image definition
├── docker-compose.yml          # Multi-service orchestration (app + eval)
├── data/
│   ├── hr_policy.txt           # Source policy document
│   └── faiss_index/            # Legacy local FAISS index (no longer used)
├── hr_assistant/
│   ├── __init__.py             # Package marker
│   ├── agent.py                # Creates the LangChain agent
│   ├── config.py               # Environment variables and RAG settings
│   ├── document_loader.py      # Loads the policy text
│   ├── embeddings.py           # Configures Jina embeddings
│   ├── evaluation.py           # LangSmith evaluation (correctness + groundedness)
│   ├── gateway.py              # LLM Gateway client (OpenAI-compatible)
│   ├── guardrails.py           # Input/output safety checks (Groq safeguard model)
│   ├── llm.py                  # Configures the main LLM via gateway
│   ├── logger.py               # Configures console and per-run file logging
│   ├── pipeline.py             # Builds the complete assistant (main entry point)
│   ├── splitter.py             # Splits documents into chunks
│   ├── tools.py                # Defines the policy search tool
│   ├── tracing.py              # Reports whether LangSmith tracing is enabled
│   └── vector_store.py         # Builds, saves, and loads Qdrant Cloud vector store
├── docs/                       # Documentation for each feature branch
│   ├── 01_logger.md            # Logging implementation
│   ├── 02_langsmith.md         # LangSmith tracing
│   ├── 04_qdrant_cloud.md      # Qdrant Cloud vector store
│   ├── 05_llmgateway.md        # LLM Gateway integration
│   ├── 06_evaluations.md       # LangSmith evaluation framework
│   ├── 07_docker.md            # Docker basics
│   ├── 08_docker_compose.md    # Docker Compose orchestration
│   ├── 09_cicd_aws_ecr_ec2.md  # CI/CD: GitHub Actions → ECR → EC2
│   ├── cicd_commands.md        # One-time AWS setup command flow
│   ├── docker-commands.md      # Docker command flow
│   ├── docker_compose_commands.md  # Docker Compose command flow
│   ├── prompt_injection_findings.md  # Prompt injection test results
│   └── attack_test_results.md  # Guardrail attack test results
├── tests/
│   └── test_ask.py             # Smoke test for CI (pytest)
├── rag.ipynb                   # Notebook for experimenting with the RAG workflow
└── .github/workflows/
    └── deploy.yml              # CI/CD pipeline (test → evaluate → build → deploy)
```

## Requirements

- Python 3.11 or newer (Dockerfile uses 3.11-slim)
- A Groq API key (for guardrails)
- A Jina AI API key (for embeddings)
- An LLM Gateway API key (for main LLM)
- A Qdrant Cloud URL and API key (for vector storage)
- A LangSmith API key (optional, for tracing and evaluation)
- A separate Groq API key for the evaluation judge (optional, for evaluation)
- Internet access when creating embeddings, querying the hosted LLM, or accessing Qdrant Cloud

The application depends on:

- [LangChain](https://www.langchain.com/) for the RAG and agent pipeline
- [Groq](https://groq.com/) through `langchain-groq` for chat completion (guardrails + judge)
- [Jina AI](https://jina.ai/) through `JinaEmbeddings` for document embeddings
- [Qdrant Cloud](https://qdrant.tech/) through `langchain-qdrant` for vector search
- [LLM Gateway](https://llmgateway.io/) for multi-provider LLM routing
- [Streamlit](https://streamlit.io/) for the web interface
- `python-dotenv` for loading local environment variables
- [LangSmith](https://smith.langchain.com/) for tracing and evaluation (optional)
- [OpenEvals](https://github.com/langchain-ai/openevals) for LLM-as-judge evaluators

## Installation on Windows

From the repository root, create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell prevents script activation, activate the environment from Command Prompt instead:

```bat
.venv\Scripts\activate.bat
```

## Configuration

Create a `.env` file in the repository root using `.env.example` as a template:

```dotenv
# Required
GROQ_API_KEY=your_groq_api_key
JINA_API_KEY=your_jina_api_key
LLMGATEWAY_API_KEY=your_llmgateway_api_key
QDRANT_URL=https://your-cluster.qdrant.cloud:6333
QDRANT_API_KEY=your_qdrant_api_key
QDRANT_COLLECTION_NAME=hr_policy

# Optional: LangSmith tracing
LANGSMITH_TRACING=false
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=hr-policy-assistant

# Optional: Evaluation judge
JUDGE_GROQ_API_KEY=your_groq_api_key_for_judge
```

Never commit API keys or copy them into source files. The `.env` file is ignored by Git. If a key has been exposed, revoke it and create a replacement.

The main runtime settings are in `hr_assistant/config.py`:

| Setting | Default | Purpose |
| --- | --- | --- |
| `DATA_FILE_PATH` | `data/hr_policy.txt` | Source policy document |
| `QDRANT_URL` | — | Qdrant Cloud cluster URL |
| `QDRANT_API_KEY` | — | Qdrant Cloud API key |
| `QDRANT_COLLECTION_NAME` | `hr_policy` | Qdrant collection name |
| `LLM_MODEL_NAME` | `gpt-oss-20b` | Main LLM model name (via gateway) |
| `GUARD_MODEL_NAME` | `openai/gpt-oss-safeguard-20b` | Input/output guardrail model |
| `JUDGE_MODEL_NAME` | `openai/gpt-oss-20b` | Evaluation judge model |
| `EMBEDDING_MODEL_NAME` | `jina-embeddings-v2-base-en` | Jina embedding model |
| `CHUNK_SIZE` | `500` | Maximum chunk size |
| `CHUNK_OVERLAP` | `50` | Overlap between chunks |
| `TOP_K_RESULTS` | `3` | Number of chunks retrieved per question |
| `LANGSMITH_TRACING` | `false` | Set to `true` to enable LangSmith tracing |
| `LANGSMITH_API_KEY` | — | LangSmith API key (required only when tracing is enabled) |
| `LANGSMITH_PROJECT` | — | LangSmith project name for traces |

LangSmith settings are optional. To enable tracing, add the following to `.env` and set your own API key and project name:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=hr-policy-assistant
```

LangChain automatically sends agent, tool, and model traces to LangSmith when tracing is enabled. The application logs whether tracing is active when it builds the assistant.

## Logging and tracing

The shared logger writes `INFO`-level events to the console and to a new file for each run, organized by date:

```
logs/
└── YYYY-MM-DD/
    └── run_HHMMSS.log
```

The logs record pipeline activity, policy search queries, user questions, and final answers. The `logs/` directory is ignored by Git. Treat these files as sensitive and avoid entering confidential employee information; delete or protect generated logs according to your organization's data-handling requirements.

LangSmith tracing is separate from local logging and is off by default. When enabled, traces are uploaded to LangSmith and can include model and tool inputs and outputs. Only enable it if your organization's data policies permit sending that information to the configured LangSmith account. See [docs/01_logger.md](docs/01_logger.md) and [docs/02_langsmith.md](docs/02_langsmith.md) for additional background.

## Run the application

### Streamlit chat interface

```powershell
streamlit run app.py
```

Streamlit opens the assistant in a browser. Ask questions such as:

- How many paid annual leave days are available?
- How many days of remote work are allowed each week?
- What is the notice period during probation?
- How long do reimbursement claims take to process?

### Command-line demo

```powershell
python main.py
```

The CLI builds the assistant and runs three sample questions.

## Guardrails (Input & Output Safety)

The assistant includes guardrails to detect and block unsafe inputs and outputs. Before the agent sees a question, and again before its answer is shown to the user, the text is passed through a safety model (Groq's `openai/gpt-oss-safeguard-20b`) with a policy describing what is not allowed.

### Input guardrail

Checks the user's question for:
- Prompt injection / jailbreak attempts
- Requests for another employee's personal, medical, or salary data

### Output guardrail

Checks the agent's answer for:
- PII leaks (specific person's private data)
- Unauthorized promises (approving leave/WFH/exceptions on the company's behalf)
- Suspicious links or credentials
- Discriminatory or toxic language

If either guardrail flags a violation, the assistant returns a safe refusal message instead of proceeding.

See [hr_assistant/guardrails.py](hr_assistant/guardrails.py) for the policy definitions and [docs/prompt_injection_findings.md](docs/prompt_injection_findings.md) for test results demonstrating the need for these guardrails.

## LLM Gateway Integration

The main HR assistant LLM communicates through [LLM Gateway](https://llmgateway.io/) instead of calling Groq directly. The gateway provides:

- An OpenAI-compatible API endpoint
- Multiple Groq credentials configured in the gateway dashboard (`groq-primary` and `groq-backup`)
- Provider routing managed by the gateway

The gateway client is created in `hr_assistant/gateway.py` using LangChain's `ChatOpenAI` pointed at `https://api.llmgateway.io/v1`. The application uses `LLMGATEWAY_API_KEY` to authenticate with the gateway.

The guardrails model continues to call Groq directly using `GROQ_API_KEY` — this was kept separate to limit the scope of the gateway integration.

See [docs/05_llmgateway.md](docs/05_llmgateway.md) for full details.

## Evaluation (LangSmith)

The project includes a LangSmith-based evaluation framework that measures:

- **Correctness** — does the assistant's answer match the reference answer?
- **Groundedness** — are the claims in the answer supported by the retrieved context?

Run the evaluation:

```powershell
python evaluate.py
```

This uploads a dataset of 10 test cases to LangSmith (creating it if needed), runs the real HR assistant against each question, and uses a separate judge LLM (direct Groq with `JUDGE_GROQ_API_KEY`) to score the answers. Results appear as an experiment in your LangSmith project.

See [docs/06_evaluations.md](docs/06_evaluations.md) for full details.

## Updating the policy document

1. Replace or edit `data/hr_policy.txt`.
2. The Qdrant Cloud collection will need to be rebuilt. Either:
   - Change `QDRANT_COLLECTION_NAME` in `.env` to a new name (the app will create a new collection), or
   - Delete the collection from the Qdrant Cloud dashboard and restart the application.

The pipeline detects that the collection is missing, re-embeds the updated document, and saves a new collection. The first build may take longer because it calls the Jina embedding service and uploads to Qdrant.

## Docker

### Build and run with Docker

```bash
# Build the image
docker build --load -t hr-assistant .

# Create a Docker-friendly .env (no spaces/quotes around =)
sed -E 's/^([A-Z_]+)\s*=\s*"?([^"]*)"?\s*$/\1=\2/' .env > .env.docker

# Run the container
docker run -d --name hr-assistant-app -p 8501:8501 --env-file .env.docker hr-assistant
```

Open `http://localhost:8501` in a browser.

See [docs/07_docker.md](docs/07_docker.md) and [docs/docker-commands.md](docs/docker-commands.md) for full command flow and explanations.

### Docker Compose

```bash
# Build and start the app (eval is hidden behind a profile)
docker compose up -d app

# Run evaluation on demand
docker compose run --rm eval

# Stop everything
docker compose down
```

See [docs/08_docker_compose.md](docs/08_docker_compose.md) and [docs/docker_compose_commands.md](docs/docker_compose_commands.md).

## CI/CD Pipeline

The project includes a GitHub Actions workflow (`.github/workflows/deploy.yml`) that runs on every push to `main`:

1. **test** — Runs the smoke test (`tests/test_ask.py`) against the real agent
2. **evaluate** — Runs a subset (5/10) of the LangSmith evaluation for a fast CI check
3. **build-and-push** — Builds the Docker image and pushes to Amazon ECR
4. **deploy** — SSHes into an EC2 instance and restarts the container with the new image

### One-time AWS setup

See [docs/09_cicd_aws_ecr_ec2.md](docs/09_cicd_aws_ecr_ec2.md) and [docs/cicd_commands.md](docs/cicd_commands.md) for the complete setup flow:

- Create ECR repository
- Set up GitHub OIDC provider and IAM role for GitHub Actions
- Create EC2 instance profile with SSM and ECR permissions
- Launch EC2 instance (Amazon Linux 2023, t3.micro)
- Create security group (port 8501 only)
- Seed runtime `.env` into SSM Parameter Store
- Configure GitHub secrets (`AWS_ROLE_ARN`, `APP_ENV_FILE`) and variable (`EC2_INSTANCE_ID`)

After setup, deploying is just `git push origin main`.

## Troubleshooting

### Missing API key

The application validates all required keys at startup. Confirm that `.env` is in the repository root and contains non-empty values for all required keys.

### The application still answers from an old policy

Change `QDRANT_COLLECTION_NAME` in `.env` to a new name and restart the application, or delete the collection from the Qdrant Cloud dashboard.

### FAISS deserialization warning (legacy)

The old local FAISS index loaded with `allow_dangerous_deserialization=True` because the index was created and stored by this project. The current version uses Qdrant Cloud instead.

### Docker env file format

Docker's `--env-file` is stricter than Python's `.env` loading. Use the `sed` command shown in the Docker section to create a `.env.docker` file with `KEY=value` format (no spaces, no quotes).

## Limitations

- The assistant can only answer questions supported by the contents of `data/hr_policy.txt`.
- Answers depend on the quality of retrieval and the configured model.
- API access to Groq, Jina, LLM Gateway, and Qdrant Cloud is required.
- The Qdrant Cloud collection must be rebuilt manually after changing the source policy (or use a new collection name).
- There is no authentication, authorization, database-backed conversation storage, or production deployment configuration beyond the provided CI/CD example.
- The Streamlit conversation history exists only for the current browser session.

## Development notes

The shared entry point is `build_hr_assistant()` in `hr_assistant/pipeline.py`. Both `app.py` and `main.py` use this function, so changes to document loading, retrieval, model configuration, or agent behavior should normally be made in the `hr_assistant/` package rather than duplicated in the entry points.

The notebook `rag.ipynb` is available for step-by-step experimentation, while the Python modules provide the reusable application implementation.

The `docs/` folder contains detailed documentation for each feature branch, explaining the implementation, files changed, and verification steps.

## Testing

Run the smoke test:

```powershell
python -m pytest tests/ -v
```

This builds the real agent (real Groq/Jina/Qdrant/LLM Gateway calls) and asks it one question — an integration check, not a mocked unit test.

## Security

- All API keys are loaded from `.env` (gitignored)
- `.dockerignore` keeps `.env`, logs, and venv out of the Docker image
- CI/CD uses GitHub OIDC for AWS authentication (no long-lived AWS keys in GitHub)
- Runtime secrets are stored in AWS SSM Parameter Store (encrypted)
- EC2 instance uses IAM instance profile (no SSH keys, access via SSM)
- Security group allows only port 8501 (no SSH)

## License

This project is for demonstration purposes only. The HR policy document is fictional and not a substitute for real HR guidance.