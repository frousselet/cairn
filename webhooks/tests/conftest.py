# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import pytest


@pytest.fixture
def enabled(settings):
    """Webhooks turned on, as an operator does with ``WEBHOOKS_ENABLED``."""
    settings.WEBHOOKS_ENABLED = True
    return settings
