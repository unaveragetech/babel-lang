"""Verification fails closed: incomplete runs are failures, not passes."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT_DIR / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


conformance = _load("conformance")
fuzz = _load("fuzz")


def test_fuzz_count_zero_is_an_error():
    with pytest.raises(SystemExit) as exc:
        fuzz.main(["--count", "0"])
    assert exc.value.code != 0


def test_fuzz_child_failure_is_a_failure(monkeypatch):
    monkeypatch.setattr(fuzz.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout="", stderr="boom"))
    assert fuzz.main(["--count", "2", "--targets", "python"]) == 1


def test_fuzz_summary_mismatch_is_a_failure(monkeypatch):
    out = "python  1/1 ok\n"  # child claims success but only ran 1 of 2
    monkeypatch.setattr(fuzz.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=out, stderr=""))
    assert fuzz.main(["--count", "2", "--targets", "python"]) == 1


def test_fuzz_skip_is_a_failure(monkeypatch):
    out = "python  0/2 ok   skip=2\n"
    monkeypatch.setattr(fuzz.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=out, stderr=""))
    assert fuzz.main(["--count", "2", "--targets", "python"]) == 1


def test_fuzz_complete_run_passes(monkeypatch):
    out = "python  2/2 ok\n"

    def fake_run(cmd, **kwargs):
        if any("conformance.py" in str(part) for part in cmd):
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        # Error programs: every target must reject them.
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="error")

    monkeypatch.setattr(fuzz.subprocess, "run", fake_run)
    assert fuzz.main(["--count", "2", "--targets", "python"]) == 0


def test_conformance_unknown_target_is_an_error():
    with pytest.raises(SystemExit) as exc:
        conformance.main(["--targets", "bogus"])
    assert exc.value.code != 0


def test_conformance_no_cases_is_a_failure():
    assert conformance.main(["--cases", "zzz_no_such_case"]) == 2


def test_conformance_verify_complete_counts():
    paths = [Path("a.bbl"), Path("b.bbl")]
    results = [conformance.Result("a", "python", "ok")]
    assert conformance.verify_complete(results, paths, ["python"])
    full = [conformance.Result(p.stem, "python", "ok") for p in paths]
    assert conformance.verify_complete(full, paths, ["python"]) == []


def test_conformance_skip_fails_by_default(monkeypatch):
    monkeypatch.setattr(conformance, "reference", lambda path: ("hi", ""))
    monkeypatch.setattr(conformance, "run_one",
                        lambda path, target, expected, only, loose: conformance.Result(path.stem, target, "skip"))
    assert conformance.main(["--targets", "java", "--cases", "01_print"]) == 1
    assert conformance.main(["--targets", "java", "--cases", "01_print", "--allow-skip"]) == 0
