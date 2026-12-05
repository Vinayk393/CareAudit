"""Export public JSON Schema artifacts without any bill examples."""

import json
from pathlib import Path

from app.schemas import AppealLetter, AuditReport, Bill, BillLineItem, Citation, Finding


def main() -> None:
    destination = Path("/app/docs/schemas")
    destination.mkdir(parents=True, exist_ok=True)
    for model in (BillLineItem, Bill, Citation, Finding, AuditReport, AppealLetter):
        (destination / f"{model.__name__}.json").write_text(json.dumps(model.model_json_schema(), indent=2))


if __name__ == "__main__":
    main()
