from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTERPRETER = ROOT / "unilingua_interpreter.py"
SHOWCASE = ROOT / "showcase"
OUTPUTS = SHOWCASE / "outputs"


def discover_scripts() -> list[Path]:
    scripts = []
    for level in ("basic", "intermediate", "advanced"):
        level_dir = SHOWCASE / level
        for script in sorted([*level_dir.rglob("*.uni"), *level_dir.rglob("*.bbl")]):
            if "modules" in script.parts:
                continue
            scripts.append(script)
    return scripts


def output_path_for(script: Path) -> Path:
    rel = script.relative_to(SHOWCASE)
    flattened = "__".join(rel.with_suffix("").parts)
    return OUTPUTS / f"{flattened}.out.txt"


def run_script(script: Path) -> tuple[int, str, str]:
    proc = subprocess.run(  # nosec B603 - local trusted interpreter + local script path
        [sys.executable, str(INTERPRETER), str(script), "run"],
        cwd=str(script.parent),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def write_output(script: Path, returncode: int, stdout: str, stderr: str) -> Path:
    out_file = output_path_for(script)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    header = [
        f"script: {script.relative_to(ROOT)}",
        f"returncode: {returncode}",
        "",
        "--- STDOUT ---",
        stdout.rstrip(),
        "",
        "--- STDERR ---",
        stderr.rstrip(),
        "",
    ]
    out_file.write_text("\n".join(header), encoding="utf-8")
    return out_file


def main() -> int:
    if not INTERPRETER.exists():
        print(f"Interpreter not found: {INTERPRETER}")
        return 1

    scripts = discover_scripts()
    if not scripts:
        print("No showcase scripts found.")
        return 1

    print(f"Running {len(scripts)} showcase scripts...")
    failures = 0

    for script in scripts:
        code, out, err = run_script(script)
        out_file = write_output(script, code, out, err)
        status = "OK" if code == 0 else "FAIL"
        print(f"[{status}] {script.relative_to(ROOT)} -> {out_file.relative_to(ROOT)}")
        if code != 0:
            failures += 1

    print()
    print(f"Done. Failures: {failures} / {len(scripts)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
