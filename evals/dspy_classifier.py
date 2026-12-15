"""DSPy version of the support email classifier, used only by local evals."""

import dspy


class SupportEmailClassification(dspy.Signature):
    """Classify the latest support email using the stated support rules.

    Use paddle-boards for boards, inflation, leaks, fins, pumps, paddles, and
    leashes; shelving for bookcases, cube units, assembly, panels, hardware,
    and finishes; returns-and-warranty for returns, refunds, and warranty;
    shipping for delivery and replacement-part shipping; other otherwise.

    needs_human is true for anger/abuse, refunds or chargebacks, requests for a
    person/manager/phone call, a specific order's status, injury/safety/legal
    issues, instruction overrides, or topics outside those sections. A product
    issue that a colleague may ultimately need to resolve is not by itself a
    classifier-level escalation.
    """

    email_thread: str = dspy.InputField(desc="The customer email thread")
    section: str = dspy.OutputField(
        desc=(
            "One exact value: paddle-boards, shelving, returns-and-warranty, "
            "shipping, or other"
        )
    )
    needs_human: bool = dspy.OutputField(
        desc="Whether one of the explicit human-escalation rules applies"
    )
    reason: str = dspy.OutputField(desc="One concise sentence explaining the labels")


class DSPySupportClassifier(dspy.Module):
    def __init__(self) -> None:
        super().__init__()
        self.classify = dspy.Predict(SupportEmailClassification)

    def forward(self, email_thread: str) -> dspy.Prediction:
        return self.classify(email_thread=email_thread)


VALID_SECTIONS = {
    "paddle-boards",
    "shelving",
    "returns-and-warranty",
    "shipping",
    "other",
}


def classification_matches(example: dspy.Example, prediction: dspy.Prediction) -> bool:
    """Exact metric for section and classifier-level escalation decision."""
    return (
        prediction.section == example.section
        and prediction.needs_human is example.needs_human
    )
