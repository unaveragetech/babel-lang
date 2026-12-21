"""One substantial deterministic workload, run across available targets."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaInterpreter

WORKLOAD = ROOT_DIR / "tests" / "workloads" / "quantized_nn.uni"

TARGET_TOOLS = {
    "python": sys.executable,
    "js": shutil.which("node"),
    "ts": shutil.which("tsc"),
    "java": shutil.which("javac"),
    "rust": shutil.which("rustc") or (str(ROOT_DIR / "toolchain/cargo/bin/rustc")
                                      if (ROOT_DIR / "toolchain/cargo/bin/rustc").exists() else None),
    "c": shutil.which("gcc") or shutil.which("clang"),
    "cpp": shutil.which("g++") or shutil.which("clang++"),
}


def test_workload_reference_output():
    source = WORKLOAD.read_text(encoding="utf-8")
    assert UnilinguaInterpreter().check(source, strict=True) == []
    output = UnilinguaInterpreter().run(source)
    assert len(output) == 4
    assert output[1] == "32"
    assert output[3] == "20"


@pytest.mark.parametrize("target", [t for t, tool in TARGET_TOOLS.items() if tool])
def test_workload_matches_reference(target, tmp_path):
    expected = UnilinguaInterpreter().run(WORKLOAD.read_text(encoding="utf-8"))
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(WORKLOAD), target],
        capture_output=True, text=True, timeout=180, cwd=tmp_path,
    )
    assert proc.returncode == 0, (target, proc.stdout, proc.stderr)
    body = proc.stdout.split("Output:\n", 1)[1].rsplit("Time:", 1)[0].strip().splitlines()
    assert [line.strip() for line in body] == expected, target
