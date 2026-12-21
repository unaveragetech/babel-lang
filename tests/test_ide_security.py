"""The IDE executes programs, so it must only answer its own page, and the
programs it runs must not reach arbitrary Python modules via IMPORT."""
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaError, UnilinguaInterpreter
from ide.backend_server import app


@pytest.fixture()
def client():
    return app.test_client()


def test_cross_origin_post_is_refused(client):
    resp = client.post(
        "/run_interpreter",
        json={"bblText": 'PRINT "hi"', "lang": "python"},
        headers={"Origin": "https://evil.example"},
    )
    assert resp.status_code == 403


def test_non_local_host_is_refused(client):
    resp = client.get("/health", headers={"Host": "evil.example"})
    assert resp.status_code == 403


def test_local_requests_still_work(client):
    assert client.get("/health").status_code == 200
    resp = client.post(
        "/run_interpreter",
        json={"bblText": 'PRINT "hi"', "lang": "python"},
        headers={"Origin": "http://localhost"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_mismatched_origin_port_is_refused(client):
    # Another local server on a different port is a different origin.
    resp = client.post(
        "/run_interpreter",
        json={"bblText": 'PRINT "hi"', "lang": "python"},
        headers={"Origin": "http://localhost:9999"},
    )
    assert resp.status_code == 403


def test_mismatched_origin_scheme_and_host_are_refused(client):
    for origin in ("https://localhost", "http://127.0.0.1"):
        resp = client.post(
            "/run_interpreter",
            json={"bblText": 'PRINT "hi"', "lang": "python"},
            headers={"Origin": origin},
        )
        assert resp.status_code == 403, origin


def test_format_escape_is_refused_in_ide(client):
    # str.format specs can reach private attributes; restricted mode blocks it.
    resp = client.post(
        "/run_interpreter",
        json={"bblText": 'x = "{0.__class__.__name__}".format(3)\nPRINT x', "lang": "python"},
    )
    data = resp.get_json()
    assert data["status"] == "error"
    resp = client.post(
        "/run_interpreter",
        json={"bblText": "IMPORT string\nPRINT 1", "lang": "python"},
    )
    assert resp.get_json()["status"] == "error"


def test_ide_refuses_import_os(client):
    resp = client.post(
        "/run_interpreter",
        json={"bblText": "IMPORT os\nPRINT os.getcwd()", "lang": "python"},
    )
    data = resp.get_json()
    assert data["status"] == "error"
    assert any("IMPORT os is not available" in line for line in data["diagnostics"])


def test_ide_allows_import_math(client):
    resp = client.post(
        "/run_interpreter",
        json={"bblText": "IMPORT math\nPRINT math.sqrt(81)", "lang": "python"},
    )
    data = resp.get_json()
    assert data["status"] == "ok"
    assert "9" in data["executionOutput"]


def test_restricted_imports_env(monkeypatch):
    monkeypatch.setenv("UNILINGUA_RESTRICT_IMPORTS", "1")
    interp = UnilinguaInterpreter()
    diagnostics = interp.check("IMPORT os\nPRINT 1", strict=True)
    assert any("IMPORT os is not available" in d for d in diagnostics)
    with pytest.raises(UnilinguaError):
        interp.run("IMPORT subprocess\nPRINT 1")
    with pytest.raises(UnilinguaError):
        interp.compile("IMPORT os\nPRINT 1")
    with pytest.raises(UnilinguaError):
        interp.run('IMPORT UNILINGUA "./modules/tools.uni" AS tools\nPRINT 1')
    assert interp.run("IMPORT math\nPRINT math.sqrt(81)") == ["9"]


def test_unrestricted_imports_still_work(monkeypatch):
    monkeypatch.delenv("UNILINGUA_RESTRICT_IMPORTS", raising=False)
    assert UnilinguaInterpreter().run("IMPORT math\nPRINT math.sqrt(81)") == ["9"]
    assert UnilinguaInterpreter().check("IMPORT os\nPRINT 1", strict=True) == []
