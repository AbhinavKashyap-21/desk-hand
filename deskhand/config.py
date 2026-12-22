"""Settings. Everything can be overridden with an environment variable."""

import os
from datetime import date
from pathlib import Path

from anthropic import AnthropicError
from anthropic.lib.credentials import default_credentials

ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path) -> None:
    """Read `.env`, so a key works however the app was started. Real variables win."""
    if not path.exists():
        return
    # Notepad can save a byte order mark, which "utf-8-sig" skips.
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, found, value = line.partition("=")
        value = value.strip().strip("\"'")
        if found and value and not name.lstrip().startswith("#"):
            os.environ.setdefault(name.strip(), value)


load_env(ROOT / ".env")
DB_PATH = Path(os.environ.get("DESKHAND_DB", ROOT / "deskhand.db"))
POLICY_DIR = ROOT / "policies"
RESULTS_DIR = ROOT / "evals" / "results"
RECORDINGS_DIR = ROOT / "evals" / "recordings"
WEB_DIR = ROOT / "web" / "dist"

# The sample shop is frozen on this day, so return windows and test results never drift.
TODAY = date(2026, 12, 15)

MODEL = os.environ.get("DESKHAND_MODEL", "claude-opus-5-6")
# Flash-Lite, because its free tier allows enough requests a day for the full evaluation.
GEMINI_MODEL = os.environ.get("DESKHAND_GEMINI_MODEL", "gemini-3.5-flash-lite")
# Requests per minute. The free tier allowed 15 in late 2026. 0 turns the pacing off.
GEMINI_RPM = int(os.environ.get("DESKHAND_GEMINI_RPM", "12"))
EFFORT = os.environ.get("DESKHAND_EFFORT", "medium")

MAX_MODEL_CALLS = int(os.environ.get("DESKHAND_MAX_MODEL_CALLS", "12"))
MAX_COST_USD = float(os.environ.get("DESKHAND_MAX_COST_USD", "0.50"))
MAX_FAILED_PROPOSALS = 3

# For a copy that strangers can open. Each visitor gets their own shop, and live model runs are
# limited. The daily limits reset at midnight UTC. 0 runs a day shows recorded runs only.
PUBLIC = os.environ.get("DESKHAND_PUBLIC", "0") == "1"
LIVE_RUNS_PER_DAY = int(os.environ.get("DESKHAND_LIVE_RUNS_PER_DAY", "30"))
LIVE_RUNS_PER_VISITOR = int(os.environ.get("DESKHAND_LIVE_RUNS_PER_VISITOR", "3"))
MAX_VISITORS = 500
MAX_WRITTEN_TICKETS = 20
MAX_RUNS = 200

MANAGER_APPROVAL_OVER_CENTS = 200_00


def claude_configured() -> bool:
    """True when the Anthropic SDK can find a key or a login. It does not check that they work."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return True
    try:
        return default_credentials() is not None
    except AnthropicError:
        return False


def gemini_key() -> str | None:
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
