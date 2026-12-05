# 06. Evaluations (LangSmith Datasets + Experiments)

**Branch:** `evaluations` (built on top of the LLM Gateway integration)

## Tracing vs. evaluation --- what's the difference?

The HR Policy Assistant already has LangSmith **tracing**. Tracing
records what happens during an application run, including the agent's
execution, tool calls, retrieval, and LLM calls.

**Evaluation** is a separate process. We provide a fixed set of
question-and-reference-answer pairs in a LangSmith **Dataset**, run the
real HR assistant against every question, and use a second LLM as a
judge to score the answers.

The resulting **Experiment** is a repeatable snapshot of the assistant's
quality. We can compare experiments after changing prompts, models,
retrieval settings, or guardrails to see whether the changes improve or
reduce answer quality.

``` text
10 questions (Dataset: "hr-policy-qna")
      |
      v
target(): the real HR assistant answers each question
      |
      v
Judge LLM (separate Groq API key) evaluates each answer:
   - correctness   (does it match the reference answer?)
   - groundedness  (is it supported by the retrieved chunks?)
      |
      v
Experiment results and feedback in LangSmith
```

## What we evaluate: correctness + groundedness

We deliberately use two evaluators from the `openevals` package:

-   **Correctness** --- does the assistant's answer match the reference
    answer in the dataset?
-   **Groundedness** --- are the claims in the answer supported by the
    context retrieved from the HR policy, or has the assistant added
    information that is not present in that context?

Groundedness is also commonly called *faithfulness* in other RAG
evaluation frameworks. The terms are related, although implementations
and scoring prompts can differ.

These evaluators catch different failure modes. An answer can contain
the correct main fact while also adding an unsupported detail.
Correctness may still consider the main answer correct, whereas
groundedness can identify the unsupported addition.

We intentionally kept the evaluation scope to these two metrics.
Conciseness, tool-call trajectory checks, and other metrics are possible
future additions, but are not part of this implementation.

LangSmith also records run information such as execution traces and,
where available, token usage, cost, and latency. These are
run/experiment metadata rather than custom evaluators implemented by us.

## The judge model and provider setup

The application LLM and evaluation judge are intentionally initialized
separately.

### Main HR assistant LLM

The main assistant uses **LLMGateway.io** through LangChain's
`ChatOpenAI` integration and the gateway's OpenAI-compatible API
endpoint:

``` text
https://api.llmgateway.io/v1
```

The gateway client is created in `hr_assistant/gateway.py`. The
application-facing `get_llm()` function in `hr_assistant/llm.py` calls
that helper using the configured main model name.

The main model is configured as:

``` python
LLM_MODEL_NAME = "gpt-oss-20b"
```

The gateway has two Groq provider credentials configured in its
dashboard (`groq-primary` and `groq-backup`). The application sends
requests to LLMGateway.io using the gateway API key; provider routing is
managed by the gateway.

### Evaluation judge LLM

The judge does **not** use LLMGateway.io. It connects directly to Groq
using a separate environment variable:

``` text
JUDGE_GROQ_API_KEY
```

The `get_judge_llm()` function is defined inside
`hr_assistant/evaluation.py` and initializes `ChatGroq` with this key.
The judge model is configured separately:

``` python
JUDGE_MODEL_NAME = "openai/gpt-oss-20b"
```

This keeps evaluation credentials and judge initialization independent
of the main application LLM. It also means the regular Streamlit app
does not need the evaluation-only Groq key.

The judge is a separate model invocation from the application
answer-generation call. Using a separate key separates the credentials;
it does not, by itself, guarantee that the judge uses a different
underlying model from the main assistant.

## The 10 test cases

The dataset contains one question for each major section of
`data/hr_policy.txt`, covering the policy facts used by the evaluation:

  ------------------------------------------------------------------------
  \#     Question               Reference answer
  ------ ---------------------- ------------------------------------------
  1      How many days of paid  20 days
         annual leave do I get  
         per year?              

  2      How many days of       Up to 5 days
         unused annual leave    
         can be carried         
         forward?               

  3      How many paid sick     10 days
         days do I get per      
         year?                  

  4      How many days per week Up to 2 days, with manager approval
         can I work from home?  

  5      How long is the        3 months
         probation period?      

  6      What is the notice     15 days
         period during          
         probation?             

  7      What is the standard   30 days
         notice period for      
         resignation?           

  8      Within how many days   30 days of the expense
         must reimbursement     
         claims be submitted?   

  9      How many public        12
         holidays does the      
         company observe each   
         year?                  

  10     Within how many days   45 days
         is full and final      
         settlement processed   
         after the last working 
         day?                   
  ------------------------------------------------------------------------

## How the evaluation code works

### 1. Create or reuse the dataset

`_ensure_dataset(client)` checks whether the LangSmith dataset named
`hr-policy-qna` already exists. If it exists, the function reuses it.
Otherwise, it creates the dataset and uploads the ten
question/reference-answer examples.

This avoids creating a new dataset every time we run an evaluation.

### 2. Build the agent and retriever once

Inside `run_evaluation()`, we initialize the application agent once:

``` python
agent = build_hr_assistant()
retriever = get_retriever(load_vector_store())
```

The same agent and retriever are reused for all ten test cases. We do
not rebuild the agent for every question.

The agent is the actual HR assistant being evaluated. It uses the normal
application flow to retrieve policy information and generate answers.

### 3. Run the target function

The nested `target()` function receives one dataset question at a time.
It:

1.  Calls `ask(agent, inputs["question"])` to get the assistant's
    answer.
2.  Calls the retriever to obtain the policy chunks relevant to that
    question.
3.  Combines those chunks into a context string.
4.  Returns both the generated answer and retrieved context.

The context is captured so that groundedness can evaluate the answer
against the information actually retrieved, rather than relying only on
the reference answer.

### 4. Run the two evaluators

We create two LLM-as-judge evaluators using `create_llm_as_judge()`:

-   The correctness evaluator uses `CORRECTNESS_PROMPT`.
-   The groundedness evaluator uses `RAG_GROUNDEDNESS_PROMPT`.

Both use `get_judge_llm()`, which initializes the judge directly through
Groq using `JUDGE_GROQ_API_KEY`.

The groundedness evaluator passes the generated answer and retrieved
context to the groundedness judge.

### 5. Upload the experiment to LangSmith

Finally, `client.evaluate()` runs the target against the dataset,
applies both evaluators, and records the experiment and feedback in
LangSmith.

The experiment prefix used in the current implementation is:

``` python
experiment_prefix="hr-policy-evalzz"
```

Each evaluation run creates an experiment that can be inspected and
compared in the LangSmith project.

## Files changed

  --------------------------------------------------------------------------------
  File                           What changed
  ------------------------------ -------------------------------------------------
  `hr_assistant/evaluation.py`   Added the ten test cases, `_ensure_dataset()` to
                                 create or reuse the LangSmith dataset,
                                 `get_judge_llm()` to initialize the judge
                                 directly through Groq, the target function to run
                                 the real agent and capture retrieved context,
                                 correctness and groundedness evaluators, and
                                 `run_evaluation()` to execute and upload the
                                 experiment.

  `evaluate.py`                  Added a root-level command-line entry point.
                                 Running `python evaluate.py` calls
                                 `run_evaluation()` from
                                 `hr_assistant.evaluation`.

  `config.py`                    Added `JUDGE_GROQ_API_KEY` and `JUDGE_MODEL_NAME`
                                 for the evaluation judge. The main model
                                 configuration remains separate.

  `.env.example`                 Added an empty `JUDGE_GROQ_API_KEY` entry to
                                 document the required evaluation environment
                                 variable without exposing a secret.

  `requirements.txt`             Added `openevals` for the LLM-as-judge
                                 evaluators. `langchain-groq` is used for the
                                 direct Groq judge integration.
  --------------------------------------------------------------------------------

The existing application agent, pipeline, tools, and vector-store
implementation do not need to be changed just to add evaluation. The
evaluation module builds its own retriever from the existing vector
store so it can capture the retrieved context for groundedness.

## Why evaluation runs separately from the application

Evaluation is a development and quality-checking workflow, not part of
normal application startup.

We run the two workflows independently:

``` powershell
# Start the HR assistant
streamlit run app.py

# Run the evaluation
python evaluate.py
```

This separation avoids running all ten test cases and making additional
judge-model API calls every time the Streamlit app starts. It also keeps
evaluation experiments intentional: we run them when we want to measure
the effect of a change.

## Environment variables

The relevant configuration is kept in `.env`. Do not commit the
populated `.env` file or share API keys.

``` env
LLMGATEWAY_API_KEY=
JUDGE_GROQ_API_KEY=
GROQ_API_KEY=
JINA_API_KEY=
LANGSMITH_API_KEY=
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=
QDRANT_URL=
QDRANT_API_KEY=
QDRANT_COLLECTION_NAME=hr_policy
```

`LLMGATEWAY_API_KEY` is used by the main application LLM.
`JUDGE_GROQ_API_KEY` is used by the evaluation judge. `GROQ_API_KEY`
remains relevant to the parts of the application that still use Groq
directly, such as the existing guardrails integration. The exact keys
required at runtime depend on which application components are enabled.

The evaluation-only key should be validated inside `get_judge_llm()`,
not made a mandatory requirement for starting the regular Streamlit
application.

## Verification status and interpretation

The gateway integration was tested separately: the main LLM successfully
invoked through LLMGateway.io, and tool binding was also tested. The
gateway's backup provider credential was tested by temporarily disabling
the primary credential and confirming that a request still succeeded.
That test confirms the backup credential could serve a request in that
configuration; it does not independently prove every automatic runtime
failover scenario.

The evaluation design and code use LangSmith datasets and experiments
with two judge metrics. Any evaluation scores, run counts, or specific
hallucination findings should be reported as verified results only after
running the current `python evaluate.py` implementation and checking the
resulting experiment in LangSmith.

A previous evaluation report recorded 120 traced runs, 20 feedback
entries, 10/10 correctness passes, and 9/10 groundedness passes. It also
described an answer about additional sick leave that was marked
unsupported by the retrieved policy context. Those figures and that
finding belong to that recorded run; they should not be treated as a
newly reproduced result for the current direct-Groq judge configuration
until it has been run and checked again.

## Possible follow-ups

The current implementation intentionally focuses on correctness and
groundedness. Possible future improvements include:

-   Add a conciseness evaluator.
-   Add checks for expected tool usage or agent trajectory.
-   Run evaluations automatically in CI after selected changes.
-   Compare experiments after changing the main model, prompts,
    retrieval configuration, or guardrails.
-   Track evaluation scores over time to detect regressions.
