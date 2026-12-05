"""CLI entry point for rebuilding retrieval indexes after `make seed`."""

from app.retrieval import run_index


if __name__ == "__main__":
    run_index()
