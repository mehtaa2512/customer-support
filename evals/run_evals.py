import asyncio
from dataclasses import dataclass

from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator, EvaluatorContext

from app.ai.decide import evaluate_async
from app.observability import flush_langfuse
from app.ai.schemas import Decision
from evals.golden_emails import GOLDEN_EMAILS


@dataclass
class SectionMatches(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> bool:
        return ctx.output.section == ctx.expected_output["section"]


@dataclass
class ActionMatches(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> bool:
        return ctx.output.action == ctx.expected_output["action"]


async def run_pipeline(email: str) -> Decision:
    """Run the decision flow directly; no Gmail or poller is involved."""
    return (await evaluate_async(email)).decision


dataset = Dataset(
    name="golden-emails",
    cases=[
        Case(
            name=case["name"],
            inputs=case["email"],
            expected_output={
                "section": case["section"],
                "action": case["action"],
            },
        )
        for case in GOLDEN_EMAILS
    ],
    evaluators=[SectionMatches(), ActionMatches()],
)


if __name__ == "__main__":
    async def main() -> None:
        # Keep the shared Pydantic AI agents on one event loop. Sequential cases
        # also avoid cross-loop state from worker threads in evaluate_sync.
        report = await dataset.evaluate(run_pipeline, max_concurrency=1)
        report.print(
            include_input=False, include_output=True, include_durations=False
        )
        flush_langfuse()

    asyncio.run(main())
