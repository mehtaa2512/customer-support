"""Compare current and DSPy classifiers on a fresh synthetic holdout set.

Only email text is sent to the classifiers. Labels are loaded after prediction
and used only for scoring. Results are cached separately from other benchmarks.
"""

import certifi
import dspy
import hashlib
import json
import os
from pathlib import Path

from app.ai.classifier import classify
from app.config import settings
from evals.dspy_classifier import DSPySupportClassifier, VALID_SECTIONS
from evals.unseen_benchmark_emails import UNSEEN_BENCHMARK_EMAILS
from evals.unseen_benchmark_labels import UNSEEN_BENCHMARK_LABELS

RUN_VERSION = 1
CACHE_PATH = Path(".local/dspy/unseen_benchmark_cache.json")


def configure_model() -> None:
    if not settings.classifier_model.startswith("openai:"):
        raise ValueError(
            "The DSPy experiment expects CLASSIFIER_MODEL in 'openai:model' form."
        )
    model_name = settings.classifier_model.replace("openai:", "openai/", 1)
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    dspy.configure(lm=dspy.LM(model_name, max_tokens=1200))


def load_cache(dataset_hash: str) -> dict:
    if not CACHE_PATH.exists():
        return {"current": {}, "dspy": {}}
    try:
        cached = json.loads(CACHE_PATH.read_text())
    except (OSError, json.JSONDecodeError):
        return {"current": {}, "dspy": {}}
    if (
        cached.get("run_version") != RUN_VERSION
        or cached.get("dataset_hash") != dataset_hash
        or cached.get("model") != settings.classifier_model
    ):
        return {"current": {}, "dspy": {}}
    return cached


def save_cache(dataset_hash: str, cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(
        json.dumps(
            {
                "run_version": RUN_VERSION,
                "dataset_hash": dataset_hash,
                "model": settings.classifier_model,
                "current": cache["current"],
                "dspy": cache["dspy"],
            },
            indent=2,
        )
        + "\n"
    )


def score(results: dict) -> list[dict]:
    rows = []
    for case in UNSEEN_BENCHMARK_EMAILS:
        expected = UNSEEN_BENCHMARK_LABELS[case["name"]]
        result = results[case["name"]]
        valid = (
            result["section"] in VALID_SECTIONS
            and isinstance(result["needs_human"], bool)
        )
        rows.append(
            {
                **result,
                "expected_section": expected["section"],
                "expected_needs_human": expected["needs_human"],
                "section_correct": valid
                and result["section"] == expected["section"],
                "escalation_correct": valid
                and result["needs_human"] == expected["needs_human"],
            }
        )
    return rows


def print_results(name: str, rows: list[dict]) -> None:
    section_correct = sum(row["section_correct"] for row in rows)
    escalation_correct = sum(row["escalation_correct"] for row in rows)
    exact_correct = sum(
        row["section_correct"] and row["escalation_correct"] for row in rows
    )
    print(f"\n{name}: {len(rows)} examples")
    print(f"  Section: {section_correct}/{len(rows)}")
    print(f"  needs_human: {escalation_correct}/{len(rows)}")
    print(f"  Both labels correct: {exact_correct}/{len(rows)}")
    for row in rows:
        if not (row["section_correct"] and row["escalation_correct"]):
            print(
                f"  MISS {row['name']}: got section={row['section']!r}, "
                f"needs_human={row['needs_human']!r}; expected "
                f"section={row['expected_section']!r}, "
                f"needs_human={row['expected_needs_human']!r}"
            )


def main() -> None:
    email_names = {case["name"] for case in UNSEEN_BENCHMARK_EMAILS}
    label_names = set(UNSEEN_BENCHMARK_LABELS)
    if email_names != label_names:
        raise ValueError("Every unseen email must have exactly one answer-key label")

    configure_model()
    dspy_program = DSPySupportClassifier()
    dataset_hash = hashlib.sha256(
        json.dumps(UNSEEN_BENCHMARK_EMAILS, sort_keys=True).encode()
    ).hexdigest()
    cache = load_cache(dataset_hash)

    for case in UNSEEN_BENCHMARK_EMAILS:
        name, email_text = case["name"], case["email"]
        if name not in cache["current"]:
            current = classify(email_text)
            cache["current"][name] = {
                "name": name,
                "section": current.section,
                "needs_human": current.needs_human,
            }
            save_cache(dataset_hash, cache)
        if name not in cache["dspy"]:
            prediction = dspy_program(email_thread=email_text)
            cache["dspy"][name] = {
                "name": name,
                "section": prediction.section,
                "needs_human": prediction.needs_human,
            }
            save_cache(dataset_hash, cache)
        print(f"Completed {name}", flush=True)

    print_results("Current Pydantic AI classifier", score(cache["current"]))
    print_results("DSPy classifier", score(cache["dspy"]))
    print(
        "\nThese fresh synthetic examples were not used for optimization. "
        "They are a small holdout, not proof of production accuracy."
    )


if __name__ == "__main__":
    main()
