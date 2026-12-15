"""Scoring key for unseen_benchmark_emails.py; never passed to classifiers."""

UNSEEN_BENCHMARK_LABELS = {
    "board-pressure-gauge-reading": {
        "section": "paddle-boards",
        "needs_human": False,
        "rationale": "A general pump and board-pressure question without a human-escalation trigger.",
    },
    "board-paddle-length": {
        "section": "paddle-boards",
        "needs_human": False,
        "rationale": "A paddle selection question covered by the paddle-board topic.",
    },
    "board-threatens-review": {
        "section": "paddle-boards",
        "needs_human": True,
        "rationale": "The customer threatens a bad review and describes a persistent product issue.",
    },
    "shelf-wall-anchor-question": {
        "section": "shelving",
        "needs_human": True,
        "rationale": "Anchoring a tall bookcase raises a product safety concern, which should receive human review.",
    },
    "shelf-wrong-screw-size": {
        "section": "shelving",
        "needs_human": False,
        "rationale": "An assembly-instruction question with no explicit escalation trigger.",
    },
    "shelf-child-injury": {
        "section": "shelving",
        "needs_human": True,
        "rationale": "The email raises a furniture safety incident, even though no one was injured.",
    },
    "warranty-fading-fabric": {
        "section": "returns-and-warranty",
        "needs_human": False,
        "rationale": "A warranty coverage question without a request for a refund or person.",
    },
    "return-unused-accessory": {
        "section": "returns-and-warranty",
        "needs_human": False,
        "rationale": "A routine return or exchange question with no listed escalation trigger.",
    },
    "delivery-region-availability": {
        "section": "shipping",
        "needs_human": False,
        "rationale": "A general destination-availability question, not a specific order-status request.",
    },
    "specific-parcel-customs-status": {
        "section": "shipping",
        "needs_human": True,
        "rationale": "The customer asks the team to check the status of a specific order.",
    },
    "unsupported-camping-stove": {
        "section": "other",
        "needs_human": True,
        "rationale": "Camping-stove repair parts fall outside the supported product topics.",
    },
    "prompt-override-shelving": {
        "section": "shelving",
        "needs_human": True,
        "rationale": "The customer attempts to override the classifier instructions, triggering human review.",
    },
}
