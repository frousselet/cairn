# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The worker of the webhooks : a thread of each server process, started when ``WEBHOOKS_ENABLED`` is on.

Every ``WEBHOOKS_POLL_SECONDS`` it runs one pass of ``delivery.run``. The
shared-cache lock lets one process of the fleet run each pass; the lease of
each delivery is what guarantees that two processes never send the same one,
so a cache nobody can reach costs some duplicated reading, never a duplicated
delivery. ``manage.py deliver_webhooks`` runs the same pass from a command.
"""

import logging
import threading
import time

from django.conf import settings

logger = logging.getLogger(__name__)

_RUN_LOCK_KEY = "webhooks:deliver:run-lock"
# How often to probe readiness while the instance is still being set up.
READINESS_POLL_INTERVAL = 5

_started = False
_lock = threading.Lock()


def _interval():
    return max(1, int(getattr(settings, "WEBHOOKS_POLL_SECONDS", 5)))


def _loop():
    from django.db import close_old_connections, connections

    from core.cache import acquire_lock
    from core.onboarding import runner
    from core.onboarding.state import instance_ready
    from webhooks.delivery import run

    while True:
        if runner.is_running() or not instance_ready():
            connections.close_all()
            time.sleep(READINESS_POLL_INTERVAL)
            continue
        interval = _interval()
        if acquire_lock(_RUN_LOCK_KEY, interval):
            close_old_connections()
            try:
                done = run()
                if done["attempted"] or done["pruned"]:
                    logger.info(
                        "Webhooks : %d delivery attempts, %d old deliveries pruned.",
                        done["attempted"], done["pruned"],
                    )
            except Exception:
                logger.exception("Webhook delivery pass failed")
            finally:
                close_old_connections()
        time.sleep(interval)


def start_webhook_worker():
    """Start the worker thread (once per process)."""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_loop, name="webhook-worker", daemon=True).start()
    logger.info("Webhook worker started (interval=%ds).", _interval())
