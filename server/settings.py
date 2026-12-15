from datetime import timedelta
import os
from pathlib import Path

CACHE_TTL_SECS = timedelta(days=7).total_seconds()
CACHE_MAX_SIZE = 100
DATA_DIR = Path(os.getenv("PSS_DATA_DIR", Path(__file__).with_name("data"))).resolve()
