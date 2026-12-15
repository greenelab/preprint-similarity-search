"""Use a staged PMC export while the retired FTP feed is being replaced."""
from pathlib import Path
import os


def staged_archives():
    path = os.environ.get("PSS_PMC_ARCHIVES")
    if not path:
        raise RuntimeError("Set PSS_PMC_ARCHIVES to a verified directory of PMC XML archives")
    root = Path(path).resolve(strict=True)
    archives = list(root.glob("*.xml.tar.gz"))
    if not archives or any(f.is_symlink() or not f.is_file() for f in archives):
        raise ValueError("Expected regular PMC archive files in a read-only directory")
    return root
