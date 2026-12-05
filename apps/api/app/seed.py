"""Run Phase 1's public-data seed workflow."""

from app.data.ingest import seed


def main() -> None:
    print(seed())


if __name__ == "__main__":
    main()

