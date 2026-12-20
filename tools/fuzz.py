"""Random-program testing: write many small Babel programs and require every target
to print exactly what the interpreter prints.

    python tools/fuzz.py                       # 30 programs, a random seed
    python tools/fuzz.py --count 100 --seed 7  # repeatable
    python tools/fuzz.py --targets c,cpp       # some targets

Failing programs are kept in fuzz_failures/ with the seed that made them.
"""

from __future__ import annotations

import argparse
import random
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
        self.lines = [f"{v} = {self.r.randint(-20, 20)}" for v in self.ints]
        self.lines.append(f"xs = [{', '.join(str(self.r.randint(-9, 9)) for _ in range(4))}]")
        self.lines.append('s = "' + self.r.choice(["ab", "héllo", "x y", ""]) + '"')

    def num(self, depth: int = 0) -> str:
        r = self.r
        if depth > 2 or r.random() < 0.35:
            return r.choice(self.ints + [str(r.randint(-9, 9)), f"xs[{r.randint(0, 3)}]", "LENGTH OF xs"])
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
        kind = r.choice(["set", "set", "add", "print", "text", "if", "for", "item", "append"])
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
        inner = indent + "    "
        if kind == "if":
            out = [f"{indent}if {self.cond()}"] + self.statement(inner, depth + 1)
            return out + [f"{indent}else"] + self.statement(inner, depth + 1)
        var = f"i{depth}"
        return [f"{indent}for {var} in 1 to {r.randint(0, 4)}", f"{inner}print {var} + a"] + self.statement(inner, depth + 1)

    def source(self) -> str:
        body: list[str] = []
        for _ in range(self.r.randint(4, 10)):
            body += self.statement("", 0)
        return "\n".join(self.lines + body + ['print "" + a + " " + b + " " + c + " " + xs']) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--targets", default="python,js,ts,java,rust,c,cpp")
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else random.randrange(1_000_000)
    print(f"fuzz: {args.count} programs from seed {seed}")

    with tempfile.TemporaryDirectory() as tmp:
        for n in range(args.count):
            Path(tmp, f"fuzz_{seed + n}.bbl").write_text(Program(seed + n).source(), encoding="utf-8")
        run = subprocess.run(  # nosec B603 - fixed argv
            [sys.executable, str(ROOT / "tools" / "conformance.py"), "--dir", tmp, "--targets", args.targets, "--details"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
        )
        print(run.stdout)
        bad = {line.split()[1].rstrip(":") for line in run.stdout.splitlines() if line.startswith("[") and "fuzz_" in line}
        if not bad:
            print("fuzz: every target agreed with the interpreter")
            return 0
        keep = ROOT / "fuzz_failures"
        keep.mkdir(exist_ok=True)
        for name in bad:
            shutil.copy(Path(tmp, f"{name}.bbl"), keep / f"{name}.bbl")
        print(f"fuzz: {len(bad)} program(s) disagreed; saved in {keep}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
