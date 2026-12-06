"""CI-safe Phase 8 evaluation entry point; never contacts a model provider."""

import json

from eval.full import run


def main() -> None:
    result = run()
    summary = {
        "suite": result["suite"],
        "cases": result["cases"],
        "clean_false_positive_rate": result["clean_false_positive_rate"],
        "provider_calls": 0,
    }
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
