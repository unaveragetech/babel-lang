"""Random-program testing: write many small Babel programs and require every target
to print exactly what the interpreter prints.

Programs mix scalars, text, lists, loops and conditionals with (in most
seeds) functions — typed and inferred, bounded recursion, list mutation
through parameters, string returns — and a class with shared-object
aliasing, so the differential run covers the shapes where targets have
historically disagreed.

    python tools/fuzz.py                       # 30 programs, a random seed
    python tools/fuzz.py --count 100 --seed 7  # repeatable
    python tools/fuzz.py --targets c,cpp       # some targets

Failing programs are kept in fuzz_failures/ with the seed that made them.
"""

from __future__ import annotations

import argparse
import random
import re
import shutil
import subprocess  # nosec B404 - runs our own conformance tool
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Program:
    def __init__(self, seed: int):
        self.r = random.Random(seed)
        self.ints = ["a", "b", "c"]
        self.with_functions = self.r.random() < 0.8
        self.with_class = self.r.random() < 0.65
        self.lines = [f"{v} = {self.r.randint(-20, 20)}" for v in self.ints]
        self.lines.append(f"xs = [{', '.join(str(self.r.randint(-9, 9)) for _ in range(4))}]")
        self.lines.append('s = "' + self.r.choice(["ab", "héllo", "x y", ""]) + '"')
        if self.with_functions:
            self.lines += self._function_defs()
        if self.with_class:
            self.lines += self._class_def()
            self.lines.append(f'c1 = NEW Counter WITH {self.r.randint(-50, 50)} AND "{self.r.choice(["x", "box", "n"])}"')
            self.lines.append("c2 = c1")

    def _function_defs(self) -> list[str]:
        r = self.r
        return [
            "function f1(p, q) -> int",
            f"    t = (p * {r.randint(1, 5)} {r.choice(['+', '-'])} q) % 1000",
            f"    if p {r.choice(['>', '<', '>=', '='])} q",
            f"        return t + {r.choice(self.ints)}",
            "    return t - q",
            "function count_down(n) -> int",
            "    if n <= 0",
            "        return 0",
            "    return 1 + count_down(n - 1)",
            "function bump(ys: array[int], d)",
            "    for i in 0 to LENGTH OF ys - 1",
            "        SET ys[i] TO ((ys[i] + d) % 1000)",
            "function label(n) -> string",
            '    return "n=" + n',
        ]

    def _class_def(self) -> list[str]:
        return [
            "class Counter",
            "    function init(self, seed: int, tag: string)",
            "        self.value = seed",
            "        self.tag = tag",
            "    function inc(self, delta: int) -> int",
            "        self.value = (self.value + delta) % 1000",
            "        return self.value",
            "    function describe(self) -> string",
            '        return self.tag + "=" + self.value',
        ]

    def num(self, depth: int = 0) -> str:
        r = self.r
        if depth > 2 or r.random() < 0.35:
            leaf = self.ints + [str(r.randint(-9, 9)), f"xs[{r.randint(0, 3)}]", "LENGTH OF xs"]
            if self.with_functions:
                leaf.append(f"f1({r.choice(self.ints)}, {r.randint(-9, 9)})")
            return r.choice(leaf)
        kind = r.random()
        if kind < 0.7:
            return f"({self.num(depth + 1)} {r.choice(['+', '-', '*'])} {self.num(depth + 1)})"
        divisor = r.choice([1, 2, 3, 7, -3, -5])  # never zero
        return f"({self.num(depth + 1)} % {divisor})"

    def small(self) -> str:
        return f"(({self.num()}) % 1000)"  # keeps repeated updates inside 64 bits

    def cond(self) -> str:
        one = f"{self.num()} {self.r.choice(['=', '!=', '<', '<=', '>', '>='])} {self.num()}"
        roll = self.r.random()
        if roll < 0.15:
            return f"{one} and {self.num()} > 0"
        if roll < 0.3:
            return f"{one} or {self.num()} in xs"
        return one

    def statement(self, indent: str, depth: int) -> list[str]:
        r = self.r
        kinds = ["set", "set", "add", "print", "text", "if", "for", "item", "append"]
        if self.with_functions:
            kinds += ["call", "call", "bump", "label"]
        if self.with_class:
            kinds += ["inc", "describe"]
        kind = r.choice(kinds)
        if depth > 1 and kind in ("if", "for"):
            kind = "print"
        if kind == "set":
            return [f"{indent}{r.choice(self.ints)} = {self.small()}"]
        if kind == "add":
            return [f"{indent}{r.choice(self.ints)} += {self.small()}"]
        if kind == "print":
            return [f"{indent}print {self.num()}"]
        if kind == "text":
            return [f'{indent}print "v=" + {r.choice(self.ints)} + " " + s + " " + xs']
        if kind == "item":
            return [f"{indent}SET xs[{r.randint(0, 3)}] TO {self.small()}"]
        if kind == "append":
            return [f"{indent}append {self.small()} to xs"] if depth == 0 else [f"{indent}print LENGTH OF xs"]
        if kind == "call":
            if r.random() < 0.5:
                return [f"{indent}print f1({r.choice(self.ints)}, {r.randint(-20, 20)})"]
            return [f"{indent}print count_down({r.randint(0, 7)})"]
        if kind == "bump":
            return [f"{indent}bump(xs, {r.randint(-9, 9)})", f"{indent}print xs"]
        if kind == "label":
            return [f"{indent}print label({r.choice(self.ints)})"]
        if kind == "inc":
            return [f"{indent}print c2.inc({r.randint(-20, 20)})"]
        if kind == "describe":
            return [f"{indent}print c1.describe()"]
        inner = indent + "    "
        if kind == "if":
            out = [f"{indent}if {self.cond()}"] + self.statement(inner, depth + 1)
            return out + [f"{indent}else"] + self.statement(inner, depth + 1)
        var = f"i{depth}"
        return [f"{indent}for {var} in 1 to {r.randint(0, 4)}", f"{inner}print {var} + a"] + self.statement(inner, depth + 1)

    def _edge_block(self) -> list[str]:
        """Defined-behaviour edges: numeric limits, negative exponents,
        evaluation order, captured loop bounds. Every target must agree."""
        r = self.r
        edge = r.choice([
            "print 9007199254740991 - 1",
            "print 4503599627370495 * 2 + 1",
            "print 9007199254740991 % 97",
            f"print {r.randint(1, 50)} / {r.randint(1, 9)} + 0.5",
            "print (-3) ** 3",
            "print 2 ** 10",
            "print [1, 2] + [3] + [4, 5]",
            f"exp_neg = 0 - {r.randint(1, 4)}",
        ])
        lines = [edge]
        if edge.startswith("exp_neg"):
            lines.append("print 2 ** exp_neg")
        lines += [
            "ticks = [0]",
            "function tick(step)",
            "    ticks[0] = ticks[0] + step",
            "    return ticks[0]",
            "function pair2(p, q)",
            "    return p * 100 + q",
            "print pair2(tick(1), tick(10))",
            "print ticks[0]",
            "grow = [10, 20, 30]",
            "for gi in 0 to LENGTH OF grow - 1",
            "    append 99 to grow",
            "    print grow[gi]",
            "print LENGTH OF grow",
            "snap = [1, 2]",
            "for each sv in snap",
            "    append 9 to snap",
            "    print sv",
            "print LENGTH OF snap",
        ]
        return lines

    def source(self) -> str:
        body: list[str] = []
        for _ in range(self.r.randint(4, 10)):
            body += self.statement("", 0)
        body += self._edge_block()
        tail = ['print "" + a + " " + b + " " + c + " " + xs']
        if self.with_class:
            tail.append("print c1.describe()")
        return "\n".join(self.lines + body + tail) + "\n"


def _parse_summary(output: str, targets: list[str]) -> dict[str, tuple[int, int, int]]:
    """{target: (ok, total, skip)} from conformance summary lines."""
    summary: dict[str, tuple[int, int, int]] = {}
    for line in output.splitlines():
        m = re.match(r"^(\w+)\s+(\d+)/(\d+) ok(?:\s+skip=(\d+))?", line.strip())
        if m and m.group(1) in targets:
            summary[m.group(1)] = (int(m.group(2)), int(m.group(3)), int(m.group(4) or 0))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--targets", default="python,js,ts,java,rust,c,cpp")
    parser.add_argument("--keep", action="store_true", help="keep the generated programs")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args(argv)

    if args.count < 1:
        parser.error("--count must be at least 1; zero programs verify nothing")
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    if not targets:
        parser.error("--targets must name at least one target")

    work = Path(tempfile.mkdtemp(prefix="babel-fuzz-"))
    for i in range(args.count):
        (work / f"fuzz_{args.seed}_{i:04d}.bbl").write_text(Program(args.seed + i).source(), encoding="utf-8")
    generated = sorted(work.glob("*.bbl"))
    if len(generated) != args.count:
        print(f"fuzz: generated {len(generated)} programs, expected {args.count}", file=sys.stderr)
        return 1

    cmd = [sys.executable, str(ROOT / "tools" / "conformance.py"),
           "--dir", str(work), "--targets", ",".join(targets),
           "--jobs", str(args.jobs), "--details"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)  # nosec B603 - fixed argv
    except subprocess.TimeoutExpired:
        print("fuzz: conformance run timed out; that is a failure, not a pass", file=sys.stderr)
        return 1
    output = proc.stdout + proc.stderr
    print(output)

    problems: list[str] = []
    if proc.returncode != 0:
        problems.append(f"conformance subprocess exited {proc.returncode}")
    summary = _parse_summary(output, targets)
    for t in targets:
        if t not in summary:
            problems.append(f"target {t}: no summary line; checks did not complete")
            continue
        ok, total, skip = summary[t]
        if total != args.count:
            problems.append(f"target {t}: completed {total} checks, expected {args.count}")
        if skip:
            problems.append(f"target {t}: {skip} check(s) skipped (missing toolchain)")
        if ok != total:
            problems.append(f"target {t}: {ok}/{total} ok")

    failing = sorted({line.split()[0] for line in output.splitlines()
                      if line.startswith("fuzz_") and " ok" not in line})
    if problems or failing:
        keep_dir = ROOT / "fuzz-failures"
        keep_dir.mkdir(exist_ok=True)
        for name in failing:
            src = work / f"{name}.bbl"
            if src.exists():
                shutil.copy(src, keep_dir / src.name)
        for problem in problems:
            print(f"fuzz: INCOMPLETE/FAILED: {problem}", file=sys.stderr)
        print(f"failing programs saved under {keep_dir}")
        return 1
    print(f"all {args.count} generated programs agree on {', '.join(targets)}")
    if not args.keep:
        shutil.rmtree(work, ignore_errors=True)
    else:
        print(f"generated programs kept in {work}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
