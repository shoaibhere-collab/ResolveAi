"""Shared configuration for the local QA scripts.

All credentials come from the environment. The scripts never contain or
default to a real password, so they can be committed and shared safely.
"""

import os
import sys


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        print(
            f"Missing required environment variable {name}. "
            "Set QA_COMPANY, QA_EMAIL, and QA_PASSWORD before running QA scripts.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return value


QA_BASE_URL = os.environ.get("QA_BASE_URL", "http://localhost:3000").rstrip("/")
QA_COMPANY = _required("QA_COMPANY")
QA_EMAIL = _required("QA_EMAIL")
QA_PASSWORD = _required("QA_PASSWORD")

# Optional role-specific accounts. Fall back to the primary QA account when a
# dedicated account is not provided.
QA_ADMIN_EMAIL = os.environ.get("QA_ADMIN_EMAIL", QA_EMAIL).strip() or QA_EMAIL
QA_AGENT_EMAIL = os.environ.get("QA_AGENT_EMAIL", QA_EMAIL).strip() or QA_EMAIL
QA_VIEWER_EMAIL = os.environ.get("QA_VIEWER_EMAIL", QA_EMAIL).strip() or QA_EMAIL
QA_VIEWER_PASSWORD = os.environ.get("QA_VIEWER_PASSWORD", QA_PASSWORD).strip() or QA_PASSWORD