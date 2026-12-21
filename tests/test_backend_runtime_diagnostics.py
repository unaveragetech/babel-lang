import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from ide.backend_server import app


BROKEN_RUNTIME_SNIPPET = """DEFINE announce(message: string) -> void
    PRINT \"Unilingua says: \" + message
END FUNCTION

CALL announce WITH \"write once, translate everywhere\"
"""


def test_run_interpreter_surfaces_runtime_failures_in_diagnostics(monkeypatch):
    # Simulate old regression scenario by forcing compile to fail with traceback-like stderr.
    from ide import backend_server as backend

    original_run = backend.subprocess.run

    class DummyResult:
        def __init__(self, returncode=0, stdout="", stderr=""):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr

    def fake_run(cmd, **kwargs):
        if len(cmd) >= 4 and cmd[2].endswith("unilingua_interpreter.py") and cmd[3] == "check":
            return DummyResult(returncode=0, stdout="No syntax problems found.\n", stderr="")
        return DummyResult(
            returncode=1,
            stdout="Compiled to output.py\nRunning output.py for language: python\nOutput:\n",
            stderr="Traceback (most recent call last):\nNameError: name '_unilingua_join' is not defined\n",
        )

    monkeypatch.setattr(backend.subprocess, "run", fake_run)

    client = app.test_client()
    resp = client.post("/run_interpreter", json={"bblText": BROKEN_RUNTIME_SNIPPET, "lang": "python"})
    data = resp.get_json()

    assert resp.status_code == 200
    assert data["status"] == "error"
    diagnostics = data.get("diagnostics", [])
    assert any("NameError" in line for line in diagnostics)
    assert any("_unilingua_join" in line for line in diagnostics)

    # Restore just in case (monkeypatch fixture also handles this).
    monkeypatch.setattr(backend.subprocess, "run", original_run)
