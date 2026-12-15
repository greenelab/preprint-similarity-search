"""Production entry point. Verify the pinned release before serving traffic."""
from pathlib import Path

from app_runner import app
from release import verify
from settings import DATA_DIR

verify(DATA_DIR, Path(__file__).resolve().with_name("SHA256SUMS"))
