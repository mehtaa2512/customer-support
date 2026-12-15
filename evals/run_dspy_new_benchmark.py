"""Compare both classifiers on ten new, synthetic email threads.

Each model receives only the email text. The answer key is used only after both
classifiers return. This makes 20 classifier model calls; it never invokes the
reply agent, reads PostgreSQL, polls Gmail, sends email, or writes tickets.
"""

import dspy
import certifi
import hashlib
import json
import os
from pathlib import Path

from app.ai.classifier import classify
from app.config import settings
from evals.dspy_classifier import DSPySupportClassifier, VALID_SECTIONS
from evals.new_benchmark_emails import NEW_BENCHMARK_EMAILS
from evals.new_benchmark_labels import NEW_BENCHMARK_LABELS

RUN_VERSION = 1
CACHE_PATH = Path(".local/dspy/new_benchmark_cache.json")


def configure_model() -> None:
    if not settings.classifier_model.startswith("openai:"):
        raise ValueError(
            "The DSPy experiment expects CLASSIFIER_MODEL in 'openai:model' form."
        )
    model_name = settings.classifier_model.replace("openai:", "openai/", 1)
    # DSPy's native transport uses Python's OpenSSL trust paths. On some macOS
    # Python installs those paths are empty, while certifi has the CA bundle
    # used by the OpenAI/Pydantic AI client.
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    # Leave temperature unset: the configured reasoning model rejects that
    # parameter. max_tokens is translated by DSPy to the supported output limit.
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
    email_names = {case["name"] for case in NEW_BENCHMARK_EMAILS}
    label_names = set(NEW_BENCHMARK_LABELS)
    if email_names != label_names:
        raise ValueError("Every synthetic email must have exactly one answer-key label")

    configure_model()
    dspy_program = DSPySupportClassifier()
    dataset_hash = hashlib.sha256(
        json.dumps(NEW_BENCHMARK_EMAILS, sort_keys=True).encode()
    ).hexdigest()
    cache = load_cache(dataset_hash)
    if cache.get("model") not in (None, settings.classifier_model):
        cache = {"current": {}, "dspy": {}}
    current_by_name = cache["current"]
    dspy_by_name = cache["dspy"]

    for case in NEW_BENCHMARK_EMAILS:
        expected = NEW_BENCHMARK_LABELS[case["name"]]
        email_text = case["email"]

        if case["name"] not in current_by_name:
            current = classify(email_text)
            current_by_name[case["name"]] = {
                "name": case["name"],
                "section": current.section,
                "needs_human": current.needs_human,
            }
            save_cache(dataset_hash, cache)

        if case["name"] not in dspy_by_name:
            prediction = dspy_program(email_thread=email_text)
            predicted_section = prediction.section
            predicted_needs_human = prediction.needs_human
            dspy_by_name[case["name"]] = {
                "name": case["name"],
                "section": predicted_section,
                "needs_human": predicted_needs_human,
            }
            save_cache(dataset_hash, cache)

        print(f"Completed {case['name']}", flush=True)

    def score(results: dict) -> list[dict]:
        rows = []
        for case in NEW_BENCHMARK_EMAILS:
            expected = NEW_BENCHMARK_LABELS[case["name"]]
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

    print_results("Current Pydantic AI classifier", score(current_by_name))
    print_results("DSPy classifier", score(dspy_by_name))
    print("\nThese ten synthetic examples are a small learning benchmark, not proof of production accuracy.")


if __name__ == "__main__":
    main()
