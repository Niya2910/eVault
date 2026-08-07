"""Unit tests for the identity domain layer."""

import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[3]
REPO_ROOT = SERVICE_DIR.parent.parent

for path in (str(REPO_ROOT), str(SERVICE_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)
