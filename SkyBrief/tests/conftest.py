import os
import sys
import tempfile

# Keep tests away from your real settings and logbook.
os.environ["SKYBRIEF_HOME"] = tempfile.mkdtemp(prefix="skybrief-test-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402


@pytest.fixture
def sent(monkeypatch):
    """Captures events the copilot would send to the sim."""
    import sim
    out = []
    monkeypatch.setattr(sim, "send", lambda e, v=0: out.append((e, v)) or True)
    return out
