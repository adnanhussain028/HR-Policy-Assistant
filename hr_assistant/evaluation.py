
"""Evaluate the HR Policy Assistant using LangSmith and OpenEvals."""

from langchain_groq import ChatGroq
from langsmith import Client, traceable
from openevals.llm import create_llm_as_judge
from openevals.prompts import CORRECTNESS_PROMPT, RAG_GROUNDEDNESS_PROMPT


from hr_assistant import config
from hr_assistant.logger import get_logger
from hr_assistant.pipeline import ask, build_hr_assistant
from hr_assistant.vector_store import get_retriever, load_vector_store

logger = get_logger(__name__)


DATASET_NAME = "hr-policy-qna"

# question paper 
TEST_CASES = [
    {
        "question": "How many annual leaves do employees get?",
        "expected_answer": "Employees get 20 days of annual leave."
    },
    {
        "question": "How many annual leaves can be carried forward?",
        "expected_answer": "Employees can carry forward up to 5 annual leaves."
    },
    {
        "question": "How many sick leaves are available?",
        "expected_answer": "Employees get 10 sick leaves."
    },
    {
        "question": "Can employees work from home?",
        "expected_answer": "Employees can work from home 2 days per week with manager approval."
    },
    {
        "question": "How long is the probation period?",
        "expected_answer": "The probation period is 3 months."
    },
    {
        "question": "What is the notice period during probation?",
        "expected_answer": "The notice period during probation is 15 days."
    },
    {
        "question": "What is the resignation notice period?",
        "expected_answer": "Employees must provide 30 days' notice when resigning."
    },
    {
        "question": "What is the deadline for submitting reimbursement claims?",
        "expected_answer": "Reimbursement claims must be submitted within 30 days."
    },
    {
        "question": "How many public holidays are provided?",
        "expected_answer": "Employees get 12 public holidays."
    },
    {
        "question": "When is the final settlement processed?",
        "expected_answer": "The final settlement is processed within 45 days."
    },
]


# making  a judge llm
def get_judge_llm() -> ChatGroq:
    """Initialize the evaluation judge directly through Groq."""

    if not config.JUDGE_GROQ_API_KEY:
        raise ValueError(
            "Missing JUDGE_GROQ_API_KEY. "
            "Please add it to your .env file."
        )

    return ChatGroq(
        model=config.JUDGE_MODEL_NAME,
        temperature=0,
        api_key=config.JUDGE_GROQ_API_KEY,
    )


# if dataset is there reuse it , if not create a new dataset 
# question paper 
def _ensure_dataset(client: Client):
    """Create the evaluation dataset if it doesn't exist or has no examples."""

    try:
        dataset = client.read_dataset(dataset_name=DATASET_NAME)

        examples = list(
            client.list_examples(dataset_id=dataset.id)
        )

        if examples:
            logger.info(
                "Dataset '%s' already exists with %d examples, reusing it",
                DATASET_NAME,
                len(examples),
            )
            return dataset

        logger.warning(
            "Dataset '%s' exists but contains no examples. Adding test cases.",
            DATASET_NAME,
        )

    except Exception:
        logger.info(
            "Creating dataset '%s' with %d example(s)",
            DATASET_NAME,
            len(TEST_CASES),
        )

        dataset = client.create_dataset(
            dataset_name=DATASET_NAME,
            description="Evaluation dataset for the HR Policy Assistant.",
        )

    client.create_examples(
        inputs=[
            {"question": case["question"]}
            for case in TEST_CASES
        ],
        outputs=[
            {"expected_answer": case["expected_answer"]}
            for case in TEST_CASES
        ],
        dataset_id=dataset.id,
    )

    logger.info(
        "Added %d examples to dataset '%s'",
        len(TEST_CASES),
        DATASET_NAME,
    )

    return dataset



# start the exam
def run_evaluation():
    """Upload the dataset (if needed)
    and run the correctness evaluation."""

    client = Client(api_key=config.LANGSMITH_API_KEY)
    dataset = _ensure_dataset(client)

    # Built once and reused for every test case, instead of rebuilding
    # the whole agent (and reconnecting to Qdrant) 10 times over.
    agent = build_hr_assistant()
    retriever = get_retriever(load_vector_store())

    # write the answers
    @traceable(name="hr_policy_eval_target")
    def target(inputs: dict) -> dict:
        """
        Run one test question through the real agent,
        and also capture
        the retrieved chunks
        so groundedness can check the answer against
        what was actually retrieved
        (not just the reference answer).
        """
        answer = ask(agent, inputs["question"])
        chunks = retriever.invoke(inputs["question"])
        context = "\n\n".join(chunk.page_content for chunk in chunks)
        return {"answer": answer, "context": context}

    # giving marks
    correctness_evaluator = create_llm_as_judge(
        prompt=CORRECTNESS_PROMPT,
        feedback_key="correctness",
        judge=get_judge_llm(),
    )

    groundedness_judge = create_llm_as_judge(
        prompt=RAG_GROUNDEDNESS_PROMPT,
        feedback_key="groundedness",
        judge=get_judge_llm(),
    )

    def groundedness_evaluator(outputs: dict, **kwargs) -> dict:
        """Check the answer is supported by the retrieved context, not invented."""

        return groundedness_judge(
            outputs=outputs["answer"],
            context=outputs["context"],
        )

    logger.info("Running evaluation against dataset '%s'", DATASET_NAME)

    return client.evaluate(
        target,
        data=dataset.name,
        evaluators=[
            correctness_evaluator,
            groundedness_evaluator,
        ],
        experiment_prefix="hr-policy-evalzz",
        description="HR policy assistant correctness + groundedness evaluation",
        max_concurrency=1,
    )

