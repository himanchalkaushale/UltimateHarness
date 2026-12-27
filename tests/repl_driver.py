"""Helpers shared by tests that wait for a background thread to reach a state."""
from __future__ import annotations

import os
import time

# A test's work tree holds its FREEHAND_HOME, so every snapshot of a turn also stores the snapshots before it: some
# hundreds of small files, which Windows takes ten times as long to create. The turns are as correct there, only slow.
PATIENCE = 4 if os.name == "nt" else 1


def wait_until(cond, timeout=20.0, what="condition"):
    end = time.time() + timeout * PATIENCE
    while time.time() < end:
        if cond():
            return
        time.sleep(0.02)
    raise AssertionError(f"timed out waiting for {what}")
