from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from unilingua_interpreter import UnilinguaInterpreter
from lang_rules.rules_factory import TargetLang

SCRIPT = ROOT / "cross_lang_tui_showcase.uni"
OUT_DIR = ROOT / "generated"

TARGET_FILES = {
    TargetLang.PYTHON: "cross_lang_tui_showcase.py",
    TargetLang.JAVASCRIPT: "cross_lang_tui_showcase.js",
    TargetLang.TYPESCRIPT: "cross_lang_tui_showcase.ts",
    TargetLang.JAVA: "Output.java",
    TargetLang.RUST: "cross_lang_tui_showcase.rs",
    TargetLang.C: "cross_lang_tui_showcase.c",
    TargetLang.CPP: "cross_lang_tui_showcase.cpp",
}


def main() -> int:
    if not SCRIPT.exists():
        print(f"Missing Unilingua script: {SCRIPT}")
        return 1

    code = SCRIPT.read_text(encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Compiling Unilingua showcase to all supported targets...")
    for target, filename in TARGET_FILES.items():
        out_path = OUT_DIR / filename
        compiler = UnilinguaInterpreter(target)
        compiler.compile(code, str(out_path))
        print(f"[OK] {target.value:>7} -> {out_path.name}")

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
