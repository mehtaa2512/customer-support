# %% [markdown]
# # Support AI playground
# Run the setup cells first. No question is submitted automatically.
# This calls the OpenAI models and reads the local knowledge base. It does not
# connect to Gmail, send email, or write ticket/message records.

# %% Find the project root and import the async evaluation flow.
from pathlib import Path
import sys

search_paths = [Path.cwd()]
try:
    search_paths.insert(0, Path(__file__).resolve().parent)
except NameError:
    pass

PROJECT_ROOT = None
for start in search_paths:
    for candidate in (start, *start.parents):
        if (candidate / "pyproject.toml").is_file():
            PROJECT_ROOT = candidate
            break
    if PROJECT_ROOT is not None:
        break

if PROJECT_ROOT is None:
    raise RuntimeError("Could not find the project root containing pyproject.toml")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ai.decide import DecisionTrace, evaluate_async
from app.observability import flush_langfuse

# %% Call this once for each question. It prints each stage of the result.
async def run_playground(
    question: str, has_attachments: bool = False
) -> DecisionTrace:
    if not question.strip():
        raise ValueError("Provide a non-empty customer question")

    thread = f"Subject: Playground question\n\nCustomer (playground):\n{question.strip()}"
    trace = await evaluate_async(thread, has_attachments=has_attachments)
    flush_langfuse()

    print(f"=== QUESTION USED ===\n{question}")
    print("=== CLASSIFIER ===")
    print(trace.classification.model_dump_json(indent=2))

    print("\n=== AGENT DRAFT ===")
    if trace.agent_reply is None:
        print("The agent was not called; the classifier or attachment rule escalated this case.")
    else:
        print(trace.agent_reply.model_dump_json(indent=2))

    print("\n=== FINAL PYTHON DECISION ===")
    print(trace.decision.model_dump_json(indent=2))
    return trace


async def ask_and_run(has_attachments: bool = False) -> DecisionTrace:
    """Prompt for one question and run it without sending an email."""
    question = input("Enter a customer question: ").strip()
    return await run_playground(question, has_attachments=has_attachments)


# In a new Interactive Window cell, run either:
#   await ask_and_run()  # prompts for a fresh question each time
#   await run_playground("Your question here")
