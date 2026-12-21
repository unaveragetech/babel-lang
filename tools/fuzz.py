"""Random-program testing: write many small Unilingua programs and require every target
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
            "base3 = 3\nexp33 = 33\nprint base3 ** exp33",
            "base2 = 2\nexp52 = 52\nprint base2 ** exp52",
            "print abs(0 - 9007199254740991)",
            "print abs(0 - 5) + abs(5)",
            "annot_x: int = 40\nannot_x = annot_x + 2\nprint annot_x",
            "annot_f: float = 3\nprint annot_f + 0.5",
            "function typed_ident(v: int) -> int\n    return v * 2\nprint typed_ident(21)",
            "membuf = MEM_NEW(3)\nMEM_SET(membuf, 1, 29)\nprint MEM_GET(membuf, 1)",
            "pow_y = 2 ** 10\nprint pow_y + 1\nprint pow_y > 100\nprint [pow_y, 0.5]",
            # Round 4: number identity, widening copies, alias contract,
            # checked sum/min/max must agree on every target.
            "num_w: number = 3\nnum_d: number = 3.0\nprint num_w + num_d\nprint num_w = num_d\nprint min(num_d, 4)",
            "arr_n: array[number] = [1, 2.0, 3]\nprint arr_n\nprint sum(arr_n)\nfirst_n: int = arr_n[0]\nprint first_n",
            "wide_src: array[int] = [1, 2]\nwide_dst: array[float] = wide_src\nwide_dst[0] = 2.5\nprint wide_src\nprint wide_dst",
            "wide_src: array[int] = [1, 2]\nwide_num: array[number] = wide_src\nappend 3.5 to wide_num\nprint wide_src\nprint wide_num",
            "alias_src: array[int] = [1, 2]\nalias_dst = alias_src\nappend 3 to alias_dst\nprint alias_src",
            "nested_w: array[array[int]] = [[1, 2], [3]]\nnested_f: array[array[float]] = nested_w\nnested_row = nested_f[0]\nnested_row[0] = 9.5\nprint nested_w\nprint nested_f",
            "print sum([1, 2, 3]) + min([3, 1, 2]) + max(3.5, 1, 2)",
            "str_a = \"ab\"\nstr_b = str_a\nstr_a = str_a + \"cd\"\nprint str_b\nprint str_a",
            # Round 5: remainder sign/boundary (JS-safe magnitudes here;
            # 64-bit boundaries are conformance case 91), nested iteration
            # contract, number equality/membership with no arithmetic.
            "print 9007199254740990 % 9007199254740991\nprint (0 - 9007199254740990) % 9007199254740991\nprint 9007199254740990 % (0 - 9007199254740991)\nprint (0 - 7) % 3\nprint 7 % (0 - 3)\nprint (0 - 7.5) % 2",
            "grid_r: array[array[int]] = [[1, 2], [3]]\nfor each grow_row in grid_r\n    append 9 to grow_row\nprint grid_r",
            "eq_n: array[number] = [1, 2.5]\nprint 1 in eq_n\nprint 1.0 in eq_n\nprint 2 in eq_n\neq_m: array[number] = [1.0, 2.5]\nprint eq_n == eq_m",
            "class EdgeP\n    function init(self, x: int)\n        self.x = x\nedge_a = NEW EdgeP WITH 1\nedge_b = NEW EdgeP WITH 1\nprint edge_a == edge_b\nprint edge_a == edge_a\nedge_ps = [edge_a]\nprint edge_b in edge_ps\nprint edge_a in edge_ps",
            # Round 6: bool/number distinctness, cross-numeric equality,
            # bool arrays, nested class identity, RANGE materialization.
            "print true == 1\nprint false == 0\nprint 1 in [true]\nprint true in [1]\nprint [true] == [1]\nprint [[true]] == [[1]]",
            "cross_i: array[int] = [1, 2]\ncross_f: array[float] = [1.0, 2.0]\ncross_n: array[number] = [1, 2.0]\nprint cross_i == cross_f\nprint cross_f == cross_i\nprint cross_i == cross_n\nprint cross_n == cross_f\nprint 1.0 in cross_i\nprint 1 in cross_f",
            "bool_xs: array[bool] = [true, false]\nprint true in bool_xs\nprint bool_xs == [true, false]\nappend true to bool_xs\nprint bool_xs\nbool_nested: array[array[bool]] = [[true]]\nprint [true] in bool_nested",
            "class EdgeQ\n    function init(self, x: int)\n        self.x = x\nedge_q = NEW EdgeQ WITH 1\nprint [[edge_q]] == [[edge_q]]\nprint [edge_q] in [[edge_q]]",
            "range_xs = RANGE 1 TO 3\nprint range_xs == [1, 2, 3]\nappend 4 to range_xs\nprint range_xs\nrange_ys = range_xs\nappend 5 to range_ys\nprint range_xs\nprint RANGE 3 TO 1 STEP -1",
            "range_step = 0 - 9007199254740991\nprint RANGE 0 TO range_step STEP range_step",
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


ERROR_SHAPES = [
    "x = 2\nn = 63\nprint x ** n\n",
    "x = -9223372036854775808\nprint abs(x)\n",
    "xs = [10, 20, 30]\nprint xs[{frac}]\n",
    "for i in {frac} to 3\n    print i\n",
    "function ident(v: int) -> int\n    return v\nprint ident({frac})\n",
    "x: int = {frac}\nprint x\n",
    "buf = MEM_NEW(4)\nprint MEM_GET(buf, {frac})\n",
    "buf = MEM_NEW({frac})\nprint buf\n",
    # Round 4 differential errors: decimal number where int is declared,
    # and element-contract violations through aliases.
    "n: number = 3.0\nx: int = n\nprint x\n",
    "n = 1 ** -1\nx: int = n\nprint x\n",
    "xs: array[int] = [1, 2]\nys = xs\nappend 3.5 to ys\nprint xs\n",
    "xs: array[int] = [1, 2]\nys = xs\nys[0] = 3.5\nprint xs\n",
    "function poke(a)\n    append 3.5 to a\nxs: array[int] = [1, 2]\npoke(xs)\nprint xs\n",
    "xs: array[int] = []\nprint min(xs)\n",
    # Round 5: nested contract through iteration; boundary overflow.
    "xs: array[array[int]] = [[1, 2]]\nfor each row in xs\n    append 3.5 to row\nprint xs\n",
    "xs: array[array[int]] = [[1, 2]]\nfor each row in xs\n    row[0] = 3.5\nprint xs\n",
    "x = -9223372036854775808\nprint x - 1\n",
    "x = -9223372036854775808\nprint x * -1\n",
    "x = 9223372036854775807\nprint x + x\n",
    # Round 6: bool arithmetic/ordering/logic and non-bool conditions.
    "print true + 1\n",
    "print true < 2\n",
    "print true > false\n",
    "print abs(true)\n",
    "print sum([true])\n",
    "print NOT 1\n",
    "x = 1\nif x\n    print 1\n",
    "step = 0\nprint RANGE 1 TO 3 STEP step\n",
]


def _error_programs(seed: int, count: int) -> list[str]:
    """Programs every target must reject: differential error agreement."""
    r = random.Random(seed ^ 0xE550)
    out = []
    for i in range(count):
        shape = ERROR_SHAPES[i % len(ERROR_SHAPES)]
        out.append(shape.format(frac=r.choice(["1.5", "0.5", "2.25", "1.0"])) + 'print "WRONG"\n')
    return out


def _run_error_programs(seed: int, count: int, targets: list[str], jobs: int) -> list[str]:
    """Fail closed: every error program must fail on every target."""
    from concurrent.futures import ThreadPoolExecutor
    programs = _error_programs(seed, count)
    problems: list[str] = []

    def check(job: tuple[int, str, str]) -> str | None:
        idx, source, target = job
        with tempfile.TemporaryDirectory(prefix="unilingua-fuzz-err-") as td:
            prog = Path(td) / "err.uni"
            prog.write_text(source, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [sys.executable, str(ROOT / "unilingua_interpreter.py"), str(prog), target],
                    capture_output=True, text=True, timeout=180, cwd=td)
            except subprocess.TimeoutExpired:
                return f"error program {idx} on {target}: timed out"
            if proc.returncode == 0:
                return f"error program {idx} on {target}: exited 0, expected an error"
            if "WRONG" in proc.stdout:
                return f"error program {idx} on {target}: printed WRONG"
            return None

    jobs_list = [(i, src, t) for i, src in enumerate(programs) for t in targets]
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for result in pool.map(check, jobs_list):
            if result:
                problems.append(result)
    print(f"error programs: {count} programs x {len(targets)} targets, "
          f"{len(jobs_list) - len(problems)}/{len(jobs_list)} rejected as required")
    return problems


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

    work = Path(tempfile.mkdtemp(prefix="unilingua-fuzz-"))
    for i in range(args.count):
        (work / f"fuzz_{args.seed}_{i:04d}.uni").write_text(Program(args.seed + i).source(), encoding="utf-8")
    generated = sorted(work.glob("*.uni"))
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

    problems += _run_error_programs(args.seed, max(len(ERROR_SHAPES), args.count // 4), targets, args.jobs)

    failing = sorted({line.split()[0] for line in output.splitlines()
                      if line.startswith("fuzz_") and " ok" not in line})
    if problems or failing:
        keep_dir = ROOT / "fuzz-failures"
        keep_dir.mkdir(exist_ok=True)
        for name in failing:
            src = work / f"{name}.uni"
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
