"""Root pytest conftest -- ensures tradingagents is importable when running from backend/."""

from __future__ import annotations

import os
import sys

_backend = os.path.abspath(os.path.dirname(__file__))
if _backend not in sys.path:
    sys.path.insert(0, _backend)
