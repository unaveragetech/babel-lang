"""Unilingua conformance tool.

Runs every program in tests/conformance/ through the reference interpreter and
through every compile target, then reports exactly where each target differs.

    python tools/conformance.py                       # everything, summary matrix
    python tools/conformance.py --targets rust,c      # some targets
    python tools/conformance.py --cases 14,class      # cases whose name contains any of these
    python tools/conformance.py --details             # show the first error / diff for each failure
    python tools/conformance.py --loose               # treat 4.0 == 4 and True == true as a match
    python tools/conformance.py --coverage            # which language parts no case exercises
    python tools/conformance.py --report gaps.md      # write a markdown gap report (and gaps.json)
    python tools/conformance.py --allow-skip          # tolerate missing toolchains (default: fail)

Verification fails closed: no cases, unknown/duplicate targets, a missing
toolchain (skip), a reference failure, or a completed-check count that does
not match cases x targets all exit non-zero. A green run means every check
actually ran and agreed.

A case may start with `COMMENT only: python` (or `python,js`) to say the feature
is deliberately limited to those targets.

Result codes: ok, fmt (matches only under --loose rules), diff (wrong output),
cerr (generated code does not build), rerr (builds, crashes), skip (toolchain
missing), n/a (case limited to other targets), ref (reference interpreter failed).
"""

from __future__ import annotations

import argparse
import concurrent.futures as futures
import dataclasses
import json
import re
import subprocess  # nosec B404 - runs the local Unilingua CLI on repo test programs
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CASE_DIR = ROOT / "tests" / "conformance"
INTERPRETER = ROOT / "unilingua_interpreter.py"
ALL_TARGETS = ["python", "js", "ts", "java", "rust", "c", "cpp"]
TIMEOUT = 90


@dataclasses.dataclass
class Result:
    case: str
    target: str
    code: str
    expected: str = ""
    actual: str = ""
    error: str = ""


def case_limits(text: str) -> list[str] | None:
    m = re.match(r"\s*COMMENT\s+only:\s*([\w, ]+)", text, re.IGNORECASE)
    return [t.strip() for t in m.group(1).split(",")] if m else None


def extract_output(stdout: str) -> str | None:
    lines = stdout.splitlines()
    try:
        start = max(i for i, line in enumerate(lines) if line.strip() == "Output:")
    except ValueError:
        return None
    body = lines[start + 1:]
    for i in range(len(body) - 1, -1, -1):
        if body[i].startswith("Time:"):
            body = body[:i]
            break
    return "\n".join(line.rstrip() for line in body).strip()


def first_error(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for ln in lines:
        if re.search(r"error|failed|exception|panicked|undefined|cannot|not found", ln, re.IGNORECASE):
            return ln[:220]
    return (lines[-1] if lines else "no output")[:220]


def run_cli(path: Path, mode: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        return subprocess.run(  # nosec B603 - fixed argv, repo-local files
            [sys.executable, str(INTERPRETER), str(path), mode],
            cwd=tmp, capture_output=True, text=True, timeout=TIMEOUT, check=False,
            encoding="utf-8", errors="replace",
        )


def loose(text: str) -> str:
    def num(m: re.Match) -> str:
        value = float(m.group())
        return str(int(value)) if value == int(value) else repr(value)

    text = re.sub(r"\bTrue\b", "true", text)
    text = re.sub(r"\bFalse\b", "false", text)
    return re.sub(r"-?\d+\.\d+", num, text)


def run_one(path: Path, target: str, expected: str, only: list[str] | None, use_loose: bool) -> Result:
    name = path.stem
    if only and target not in only:
        return Result(name, target, "n/a")
    try:
        proc = run_cli(path, target)
    except subprocess.TimeoutExpired:
        return Result(name, target, "rerr", expected, "", "timed out")
    out = proc.stdout + "\n" + proc.stderr
    if proc.returncode == 2 and "execution skipped" in out and "not found" in out:
        return Result(name, target, "skip", error=first_error(out))
    actual = extract_output(proc.stdout)
    if actual is None or proc.returncode != 0:
        phase = "cerr" if re.search(r"compil|Error:|error\[|error:", out, re.IGNORECASE) and actual is None else "rerr"
        return Result(name, target, phase, expected, actual or "", first_error(out))
    if actual == expected:
        return Result(name, target, "ok", expected, actual)
    if loose(actual) == loose(expected):
        return Result(name, target, "fmt", expected, actual)
    return Result(name, target, "diff", expected, actual)


def reference(path: Path) -> tuple[str | None, str]:
    proc = run_cli(path, "run")
    if proc.returncode != 0:
        return None, first_error(proc.stderr + proc.stdout)
    return proc.stdout.replace("\r\n", "\n").rstrip().replace("\r", ""), ""


# ---------------------------------------------------------------------------
# Coverage: which statements and expression parts do the cases exercise?
# ---------------------------------------------------------------------------

def coverage(paths: list[Path]) -> int:
    import unilingua_interpreter as bi
    from unilingua_expr import ExprError, parse_expression, walk

    statement_kinds = sorted(
        cls.__name__ for cls in vars(bi).values()
        if isinstance(cls, type) and issubclass(cls, bi.Statement) and cls is not bi.Statement
    )
    expression_kinds = sorted(__import__("unilingua_expr")._NODE_KINDS)
    seen_stmt: dict[str, set[str]] = {}
    seen_expr: dict[str, set[str]] = {}

    def visit(body, case):
        for stmt in body:
            seen_stmt.setdefault(type(stmt).__name__, set()).add(case)
            texts = []
            for name in ("expr", "condition", "iterable", "index", "pointer_expr"):
                value = getattr(stmt, name, None)
                if isinstance(value, str) and value:
                    texts.append(value)
            texts.extend(getattr(stmt, "args", None) or [])
            for branch in getattr(stmt, "branches", None) or []:
                if branch.condition:
                    texts.append(branch.condition)
                visit(branch.body, case)
            for text in texts:
                try:
                    for node in walk(parse_expression(text)):
                        seen_expr.setdefault(node[0], set()).add(case)
                except ExprError:
                    pass
            for inner in ("body", "methods"):
                if isinstance(getattr(stmt, inner, None), list):
                    visit(getattr(stmt, inner), case)

    for path in paths:
        program = bi.UnilinguaParser(path.read_text(encoding="utf-8")).parse()
        visit(program.body, path.stem)

    missing = 0
    print("Statement kinds not exercised by any case:")
    for kind in statement_kinds:
        if kind not in seen_stmt:
            print(f"  - {kind}")
            missing += 1
    print("Expression parts not exercised by any case:")
    for kind in expression_kinds:
        if kind not in seen_expr:
            print(f"  - {kind}")
            missing += 1
    print(f"\n{len(statement_kinds) - sum(k not in seen_stmt for k in statement_kinds)}/{len(statement_kinds)} statement kinds, "
          f"{len(expression_kinds) - sum(k not in seen_expr for k in expression_kinds)}/{len(expression_kinds)} expression parts covered")
    return 1 if missing else 0


# ---------------------------------------------------------------------------

SYMBOL = {"ok": "ok", "fmt": "fmt", "diff": "DIFF", "cerr": "CERR", "rerr": "RERR", "skip": "skip", "n/a": " . ", "ref": "REF!"}


def verify_complete(results: list[Result], paths: list[Path], targets: list[str]) -> list[str]:
    """Problems with the run itself, separate from per-case results."""
    problems = []
    expected = len(paths) * len(targets)
    if len(results) != expected:
        problems.append(f"completed {len(results)} checks, expected {expected} "
                        f"({len(paths)} cases x {len(targets)} targets)")
    for t in targets:
        count = sum(1 for r in results if r.target == t)
        if count != len(paths):
            problems.append(f"target {t}: completed {count} checks, expected {len(paths)}")
    seen = {(r.case, r.target) for r in results}
    if len(seen) != len(results):
        problems.append("duplicate checks in results")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--targets", default=",".join(ALL_TARGETS))
    parser.add_argument("--cases", default="")
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--loose", action="store_true")
    parser.add_argument("--coverage", action="store_true")
    parser.add_argument("--report", default="")
    parser.add_argument("--allow-skip", action="store_true",
                        help="tolerate targets whose toolchain is missing (default: incomplete = failure)")
    parser.add_argument("--dir", default="", help="run the .uni (or legacy .bbl) programs in this folder instead")
    args = parser.parse_args(argv)

    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    if not targets:
        parser.error("--targets must name at least one target")
    unknown = [t for t in targets if t not in ALL_TARGETS]
    if unknown:
        parser.error(f"unknown target(s): {', '.join(unknown)}; choose from {', '.join(ALL_TARGETS)}")
    if len(set(targets)) != len(targets):
        parser.error("--targets contains duplicates")

    case_dir = Path(args.dir).resolve() if args.dir else CASE_DIR
    if not case_dir.is_dir():
        print(f"conformance: case directory not found: {case_dir}", file=sys.stderr)
        return 2
    paths = sorted([*case_dir.glob("*.uni"), *case_dir.glob("*.bbl")])
    if args.cases:
        wanted = [w.strip() for w in args.cases.split(",") if w.strip()]
        paths = [p for p in paths if any(w in p.stem for w in wanted)]
    if not paths:
        print("conformance: no cases matched; refusing to report success on zero checks", file=sys.stderr)
        return 2
    if args.coverage:
        return coverage(sorted([*CASE_DIR.glob("*.uni"), *CASE_DIR.glob("*.bbl")]))

    with futures.ThreadPoolExecutor(args.jobs) as pool:
        refs = dict(zip([p.stem for p in paths], pool.map(reference, paths)))
        jobs = []
        for p in paths:
            expected, ref_error = refs[p.stem]
            only = case_limits(p.read_text(encoding="utf-8"))
            for t in targets:
                if expected is None:
                    jobs.append(futures.Future())
                    jobs[-1].set_result(Result(p.stem, t, "ref", error=ref_error))
                else:
                    jobs.append(pool.submit(run_one, p, t, expected, only, args.loose))
        results = [j.result() for j in jobs]

    by_case: dict[str, dict[str, Result]] = {}
    for r in results:
        by_case.setdefault(r.case, {})[r.target] = r
    effective = lambda r: "ok" if (r.code == "fmt" and args.loose) else r.code  # noqa: E731

    width = max(len(c) for c in by_case) if by_case else 10
    print(f"{'case'.ljust(width)}  " + "  ".join(t.center(4) for t in targets))
    for case, row in by_case.items():
        print(f"{case.ljust(width)}  " + "  ".join(SYMBOL[effective(row[t])].center(4) for t in targets))
    print()
    totals = {t: {} for t in targets}
    for r in results:
        totals[r.target][effective(r)] = totals[r.target].get(effective(r), 0) + 1
    for t in targets:
        counted = {k: v for k, v in totals[t].items() if k != "n/a"}
        total = sum(counted.values())
        print(f"{t:7} {counted.get('ok', 0)}/{total} ok   " + "  ".join(f"{k}={v}" for k, v in sorted(counted.items()) if k != "ok"))

    incomplete = verify_complete(results, paths, targets)
    for problem in incomplete:
        print(f"conformance: INCOMPLETE: {problem}", file=sys.stderr)
    skipped = [r for r in results if r.code == "skip"]
    if skipped and not args.allow_skip:
        print(f"conformance: INCOMPLETE: {len(skipped)} check(s) skipped (missing toolchain); "
              "install it or pass --allow-skip to tolerate", file=sys.stderr)
    failing = [r for r in results if effective(r) not in ("ok", "n/a", "skip")]
    if args.details:
        print("\n--- details ---")
        for r in failing:
            print(f"\n[{r.target}] {r.case}: {r.code}")
            if r.code == "diff" or r.code == "fmt":
                print("  expected:", r.expected.replace("\n", " | ")[:200])
                print("  actual:  ", r.actual.replace("\n", " | ")[:200])
            else:
                print("  ", r.error)

    if args.report:
        out = Path(args.report)
        lines = ["# Unilingua conformance gaps", "", f"{len(paths)} cases x {len(targets)} targets.", ""]
        lines.append("| case | " + " | ".join(targets) + " |")
        lines.append("|---|" + "---|" * len(targets))
        for case, row in by_case.items():
            lines.append(f"| {case} | " + " | ".join(SYMBOL[effective(row[t])].strip() or "." for t in targets) + " |")
        lines += ["", "## Failures by target", ""]
        for t in targets:
            bad = [r for r in failing if r.target == t]
            lines.append(f"### {t} ({len(bad)})")
            for r in bad:
                detail = r.error if r.code in ("cerr", "rerr", "ref") else f"expected `{r.expected[:80]}` got `{r.actual[:80]}`"
                lines.append(f"- `{r.case}` {r.code}: {detail.replace(chr(10), ' | ')}")
            lines.append("")
        out.write_text("\n".join(lines), encoding="utf-8")
        out.with_suffix(".json").write_text(json.dumps([dataclasses.asdict(r) for r in results], indent=1), encoding="utf-8")
        print(f"\nreport written to {out}")
    if incomplete or (skipped and not args.allow_skip):
        return 1
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
