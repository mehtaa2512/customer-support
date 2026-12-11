from typing import Literal

from pydantic import BaseModel, Field

Section = Literal[
    "paddle-boards",
    "shelving",
    "returns-and-warranty",
    "shipping",
    "other",
]


class Classification(BaseModel):
    section: Section
    language: str = Field(description="Language of the latest customer message")
    needs_human: bool = Field(
        description="True when an always-escalate rule applies"
    )
    reason: str = Field(description="One sentence explaining the classification")
    acknowledgement: str = Field(
        description=(
            "A short receipt note in the customer's language, saying a colleague "
            "will reply within one business day, signed Harbor & Pine support"
        )
    )


class Issue(BaseModel):
    product: Literal["paddle-board", "shelving"]
    problem: Literal[
        "missing-accessory",
        "slow-leak",
        "seam-split",
        "missing-hardware",
        "damaged-panels",
        "damaged-frame",
        "wrong-finish",
    ]
    order_number: str | None = None
    days_since_delivery: int | None = None
    valve_checked: bool = Field(
        default=False, description="True only if the customer reports doing the valve check"
    )
    part_numbers: list[str] = Field(
        default_factory=list,
        description="Damaged panel identifiers, such as HP-S3-04",
    )


class AgentReply(BaseModel):
    action: Literal["reply", "escalate"]
    reply: str = Field(description="Customer email text in plain text")
    reasoning: str = Field(description="Knowledge-base facts used and decision rationale")
    enough_information: bool = Field(
        description="True only if the knowledge base supports an accurate answer"
    )
    promises_an_action: bool = Field(
        description="True if the draft promises a refund, shipment, replacement, date, or call"
    )
    issue: Issue | None = Field(
        default=None,
        description="Structured details when the customer reports a product problem",
    )


class Decision(BaseModel):
    action: Literal["reply", "escalate"]
    section: str
    reply: str
    reason: str
    proposed_action: str | None = None
