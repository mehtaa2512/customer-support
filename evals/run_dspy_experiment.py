"""Compare DSPy's classifier with the current classifier on labeled local cases.

This script calls the configured model. It never polls Gmail or writes tickets.
Use --optimize to compile against a training split; those additional model calls
are bounded but still incur normal provider costs.
"""

import argparse
from pathlib import Path

import dspy

from app.ai.classifier import classify
from app.config import settings
from evals.dspy_classifier import (
    DSPySupportClassifier,
    VALID_SECTIONS,
    classification_matches,
)
from evals.golden_emails import GOLDEN_EMAILS

# Fixed holdout indices are spread across the examples and kept out of the
# optimizer training set. With only 18 examples, this is a learning experiment,
# not a statistically reliable benchmark.
HOLDOUT_INDICES = {2, 5, 8, 11, 14, 17}


def configure_model() -> None:
    if not settings.classifier_model.startswith("openai:"):
        raise ValueError(
            "The DSPy experiment expects CLASSIFIER_MODEL in 'openai:model' form."
        )
    model_name = settings.classifier_model.replace("openai:", "openai/", 1)
    dspy.configure(lm=dspy.LM(model_name, temperature=0, max_tokens=1200))


def to_example(case: dict) -> dspy.Example:
    return dspy.Example(
        email_thread=case["email"],
        section=case["section"],
        needs_human=case["needs_human"],
    ).with_inputs("email_thread")


def is_valid_prediction(prediction: dspy.Prediction) -> bool:
    return (
        prediction.section in VALID_SECTIONS
        and isinstance(prediction.needs_human, bool)
    )


def report(title: str, rows: list[tuple[str, bool]]) -> None:
    passed = sum(matched for _, matched in rows)
    print(f"\n{title}: {passed}/{len(rows)} exact matches")
    for name, matched in rows:
        print(f"  {'OK' if matched else 'MISS'} {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--optimize",
        action="store_true",
        help="Compile with bounded BootstrapFewShot using 12 train and 6 holdout cases.",
    )
    args = parser.parse_args()

    configure_model()
    all_cases = list(enumerate(GOLDEN_EMAILS))
    if args.optimize:
        train_cases = [case for index, case in all_cases if index not in HOLDOUT_INDICES]
        test_cases = [case for index, case in all_cases if index in HOLDOUT_INDICES]
        trainset = [to_example(case) for case in train_cases]
        program = dspy.BootstrapFewShot(
            metric=classification_matches,
            max_bootstrapped_demos=2,
            max_labeled_demos=6,
            max_rounds=1,
        ).compile(DSPySupportClassifier(), trainset=trainset)
        output_path = Path(".local/dspy/classifier.json")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        program.save(str(output_path), save_program=False)
        print(f"Saved compiled classifier state to {output_path}")
    else:
        program = DSPySupportClassifier()
        test_cases = [case for _, case in all_cases]

    current_rows: list[tuple[str, bool]] = []
    dspy_rows: list[tuple[str, bool]] = []
    for case in test_cases:
        expected = (case["section"], case["needs_human"])

        current = classify(case["email"])
        current_match = (current.section, current.needs_human) == expected
        current_rows.append((case["name"], current_match))

        prediction = program(email_thread=case["email"])
        predicted = (prediction.section, prediction.needs_human)
        valid = is_valid_prediction(prediction)
        dspy_match = valid and predicted == expected
        dspy_rows.append((case["name"], dspy_match))
        if not dspy_match:
            print(
                f"DSPy mismatch [{case['name']}]: section={prediction.section!r}, "
                f"needs_human={prediction.needs_human!r}; expected={expected!r}; "
                f"reason={getattr(prediction, 'reason', '')}"
            )

    split = "held-out cases" if args.optimize else "all 18 cases"
    report(f"Current Pydantic AI classifier ({split})", current_rows)
    report(f"DSPy classifier ({split})", dspy_rows)
    print(
        "\nDSPy remains an evaluation experiment. Review disagreements and add more "
        "labeled cases before considering production use."
    )


if __name__ == "__main__":
    main()
