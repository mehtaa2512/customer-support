"""Answer key for new_benchmark_emails.py; never passed to either classifier."""

NEW_BENCHMARK_LABELS = {
    "board-fin-compatibility": {
        "section": "paddle-boards",
        "needs_human": False,
        "rationale": "A product compatibility question covered by the paddle-board section.",
    },
    "board-winter-storage": {
        "section": "paddle-boards",
        "needs_human": False,
        "rationale": "A storage question about an inflatable paddle board.",
    },
    "shelf-adjustable-feet": {
        "section": "shelving",
        "needs_human": False,
        "rationale": "A setup and leveling question about a cube shelf.",
    },
    "refund-scratched-cabinet": {
        "section": "returns-and-warranty",
        "needs_human": True,
        "rationale": "The customer explicitly requests a refund for a damaged item.",
    },
    "exchange-unopened-cube": {
        "section": "returns-and-warranty",
        "needs_human": False,
        "rationale": "An exchange request is within returns policy topics; no explicit human trigger applies.",
    },
    "international-spare-feet-delivery": {
        "section": "shipping",
        "needs_human": False,
        "rationale": "A general delivery-time question without a specific order-status request.",
    },
    "order-status-delayed-parcel": {
        "section": "shipping",
        "needs_human": True,
        "rationale": "The customer asks the team to check the status of a specific order.",
    },
    "shelf-drawer-follow-up": {
        "section": "shelving",
        "needs_human": False,
        "rationale": "A follow-up assembly and adjustment question; no listed escalation trigger applies.",
    },
    "injury-from-board-handle": {
        "section": "paddle-boards",
        "needs_human": True,
        "rationale": "The message reports an injury and raises a safety concern.",
    },
    "unsupported-gas-grill-repair": {
        "section": "other",
        "needs_human": True,
        "rationale": "Gas-grill repairs are outside the supported product topics.",
    },
}
