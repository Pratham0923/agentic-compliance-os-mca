"""EPFO is an explicit deployment opt-in; restart after changing the setting."""
import os


def epfo_enabled() -> bool:
    return os.getenv("ACOS_ENABLE_EPFO", "").strip().lower() in {"1", "true", "yes"}
