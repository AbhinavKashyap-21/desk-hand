"""Settings. Everything can be overridden with an environment variable."""

import os
from datetime import date
from pathlib import Path

from anthropic import AnthropicError
from anthropic.lib.credentials import default_credentials

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("DESKHAND_DB", ROOT / "deskhand.db"))
POLICY_DIR = ROOT / "policies"
RESULTS_DIR = ROOT / "evals" / "results"
WEB_DIR = ROOT / "web" / "dist"

# The sample shop is frozen on this day, so return windows and test results never drift.
TODAY = date(2026, 12, 15)

MODEL = os.environ.get("DESKHAND_MODEL", "claude-opus-5-6")
EFFORT = os.environ.get("DESKHAND_EFFORT", "medium")

MAX_MODEL_CALLS = int(os.environ.get("DESKHAND_MAX_MODEL_CALLS", "12"))
MAX_COST_USD = float(os.environ.get("DESKHAND_MAX_COST_USD", "0.50"))
MAX_FAILED_PROPOSALS = 3

MANAGER_APPROVAL_OVER_CENTS = 200_00


def claude_configured() -> bool:
    """True when the Anthropic SDK can find a key or a login. It does not check that they work."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return True
    try:
        return default_credentials() is not None
    except AnthropicError:
        return False
