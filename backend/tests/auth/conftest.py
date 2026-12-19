"""Fixtures specific to the authentication tests.

The ``client`` fixture lives in ``tests/conftest.py`` so every API suite can
use it.
"""

import pytest


@pytest.fixture
def signup_payload() -> dict:
    return {
        "company_name": "Acme",
        "company_slug": "acme",
        "email": "owner@acme.test",
        "full_name": "Acme Owner",
        "password": "correct horse battery",
    }
