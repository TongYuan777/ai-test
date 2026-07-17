"""CLI entry point for AI Vision Controller."""

import sys

from ai_vision_controller.app import run_app


def main() -> int:
    """Run the application."""
    return run_app(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
