"""The C arena must stay O(1) per allocation.

Round 2 tracked allocations in a registry array and linear-searched it on
every realloc, which made allocation-heavy programs quadratic (the expert
review measured ~40x slower, and graphics workloads timed out). These
tests use generous bounds: they exist to catch a return to quadratic
behaviour, not to benchmark the machine.
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]

ALLOC_PROGRAM = """\
total = 0
for i in 1 to {count}
    xs = []
    for j in 1 to 8
        append j to xs
    total += xs[7]
print total
"""

# Graphics-like: build a fresh framebuffer of pixel lists every frame.
FRAME_PROGRAM = """\
checksum = 0
for frame in 1 to 120
    pixels = []
    for y in 0 to 63
        row = []
        for x in 0 to 63
            append (x * y + frame) % 251 to row
        append row to pixels
    checksum = (checksum + pixels[63][63] + pixels[32][17]) % 100000
print checksum
"""


def run_c(tmp_path, name, source):
    prog = tmp_path / name
    prog.write_text(source, encoding="utf-8")
    start = time.monotonic()
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(prog), "c"],
        capture_output=True, text=True, timeout=120, cwd=tmp_path,
    )
    elapsed = time.monotonic() - start
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    return proc.stdout, elapsed


@pytest.mark.skipif(not (shutil.which("gcc") or shutil.which("clang")),
                    reason="no C compiler")
def test_c_allocation_scaling(tmp_path):
    # 60k list allocations: quadratic tracking took seconds of runtime
    # alone at this size; O(1) tracking finishes compile+run in ~1s.
    out, elapsed = run_c(tmp_path, "alloc.uni", ALLOC_PROGRAM.format(count=60000))
    assert "480000" in out
    assert elapsed < 10, f"C allocation program took {elapsed:.1f}s (quadratic arena?)"


@pytest.mark.skipif(not (shutil.which("gcc") or shutil.which("clang")),
                    reason="no C compiler")
def test_c_framebuffer_workload(tmp_path):
    out, elapsed = run_c(tmp_path, "frames.uni", FRAME_PROGRAM)
    assert elapsed < 10, f"C framebuffer workload took {elapsed:.1f}s"


# Graphics-like: build each frame as one growing string, pixel by pixel.
STRING_FRAME_PROGRAM = """\
out = ""
for frame in 1 to 60
    line = ""
    for y in 0 to 47
        for x in 0 to 63
            v = (x * y + frame) % 10
            line = line + v
        line = line + "x"
    out = line
print LENGTH OF out
"""


@pytest.mark.skipif(not (shutil.which("gcc") or shutil.which("clang")),
                    reason="no C compiler")
def test_c_string_frame_workload(tmp_path):
    # Round 3 expert: C ray tracing 6.7s vs C++ 0.575s. Root cause was
    # quadratic string concatenation (copy the whole frame per pixel);
    # copy-on-write growth keeps it linear. Generous bound.
    out, elapsed = run_c(tmp_path, "stringframe.uni", STRING_FRAME_PROGRAM)
    assert "3120" in out
    assert elapsed < 10, f"C string-frame workload took {elapsed:.1f}s (quadratic concat?)"
