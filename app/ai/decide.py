from dataclasses import dataclass

from app.ai.agent import write_reply, write_reply_async
from app.ai.classifier import classify, classify_async
from app.ai.rules import CUSTOMER_STEPS, resolve_issue
from app.ai.schemas import AgentReply, Classification, Decision
from app.observability import trace_workflow


@dataclass
class DecisionTrace:
    """Intermediate outputs from one run of the support decision pipeline."""

    classification: Classification
    agent_reply: AgentReply | None
    decision: Decision


def _build_trace(
    classification: Classification,
    answer: AgentReply | None,
    has_attachments: bool = False,
) -> DecisionTrace:
    def escalate(reason: str, proposed_action: str | None = None) -> DecisionTrace:
        decision = Decision(
            action="escalate",
            section=classification.section,
            reply=classification.acknowledgement,
            reason=reason,
            proposed_action=proposed_action,
        )
        return DecisionTrace(classification, answer, decision)

    if has_attachments:
        return escalate("The email has attachments")
    if classification.needs_human:
        return escalate(classification.reason)

    if answer is None:
        raise ValueError("An agent reply is required when the case is not escalated")
    if answer.action == "escalate":
        return escalate(answer.reasoning)
    if not answer.enough_information:
        return escalate("The knowledge base does not support a reliable answer")
    if answer.issue is not None:
        step = resolve_issue(answer.issue)
        if step not in CUSTOMER_STEPS:
            return escalate(f"A colleague must arrange the next step: {step}", step)
    if answer.promises_an_action:
        return escalate("The draft promises an action that requires a colleague")

    decision = Decision(
        action="reply",
        section=classification.section,
        reply=answer.reply,
        reason=answer.reasoning,
    )
    return DecisionTrace(classification, answer, decision)


@trace_workflow("support-email-decision")
def evaluate(thread: str, has_attachments: bool = False) -> DecisionTrace:
    """Run synchronously for the poller and expose each intermediate result."""
    classification = classify(thread)
    if has_attachments or classification.needs_human:
        return _build_trace(classification, None, has_attachments)
    answer = write_reply(thread, classification.section)
    return _build_trace(classification, answer)


@trace_workflow("support-email-decision")
async def evaluate_async(
    thread: str, has_attachments: bool = False
) -> DecisionTrace:
    """Run asynchronously for notebooks with an already-active event loop."""
    classification = await classify_async(thread)
    if has_attachments or classification.needs_human:
        return _build_trace(classification, None, has_attachments)
    answer = await write_reply_async(thread, classification.section)
    return _build_trace(classification, answer)


def decide(thread: str, has_attachments: bool = False) -> Decision:
    """Production entry point: run the pipeline and return its final decision."""
    return evaluate(thread, has_attachments).decision
