<p align="center">
  <img src="docs/img/banner.svg" alt="Unilingua: a programming language you can read out loud" width="100%">
</p>

<p align="center">
  <a href="https://github.com/unaveragetech/unilingua/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/unaveragetech/unilingua/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: SDUC 1.1" src="https://img.shields.io/badge/license-SDUC%201.1-6d28d9"></a>
  <img alt="Version 0.6.0" src="https://img.shields.io/badge/version-0.6.0-7c3aed">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/runs%20on-Python%203.11%2B-3776ab?logo=python&logoColor=white">
  <img alt="7 targets" src="https://img.shields.io/badge/compiles%20to-7%20languages-2563eb">
  <img alt="Conformance 99 cases" src="https://img.shields.io/badge/conformance-99%20cases-16a34a">
  <img alt="Syntax: English-like" src="https://img.shields.io/badge/syntax-English--like-f59e0b">
  <a href="docs/UNILINGUA_USER_GUIDE.md"><img alt="Docs" src="https://img.shields.io/badge/docs-read%20the%20guide-0ea5e9"></a>
</p>

<p align="center">
  <b>Write the idea once.</b> Run it, or turn it into
  <code>Python</code> · <code>JavaScript</code> · <code>TypeScript</code> · <code>Java</code> · <code>Rust</code> · <code>C</code> · <code>C++</code>
</p>

<p align="center">
  <a href="#try-it-in-60-seconds">Quick start</a> ·
  <a href="docs/BLUE_PAPER.md">Blue Paper</a> ·
  <a href="docs/WHY_UNILINGUA.md">Why Unilingua</a> ·
  <a href="docs/SYNTAX_COMPARED.md">Compared to other languages</a> ·
  <a href="docs/UNILINGUA_USER_GUIDE.md">Guide</a> ·
  <a href="examples/README.md">Examples</a>
</p>

---

> **Renamed in 0.6.0:** this language was called Babel Lang until 0.5.0. It is now **Unilingua** (the old name collided with the JavaScript Babel compiler). Programs use the `.uni` extension; legacy `.bbl` files, `IMPORT BABEL`, `BABEL_*` environment variables and a deprecated `babel` command still work for now. See [CHANGELOG.md](CHANGELOG.md).


**A programming language you can read out loud.**

```unilingua
function grade(score: int) -> string
    if score >= 90
        return "A"
    else if score >= 80
        return "B"
    else
        return "Keep going"

for each s in [95, 82, 40]
    print s + " -> " + grade(s)
```

```
95 -> A
82 -> B
40 -> Keep going
```

Unilingua is built around one idea: **a program should say what you mean, in words you already know, and nothing more.** No semicolons to forget, no braces to match, no type gymnastics before you can print "hello". Then, once your idea works, the same program can be turned into real **Python, JavaScript, TypeScript, Java, Rust, C or C++** and behaves the same in all of them.

It is a language for learning, for sketching ideas, and for anyone who has ever thought "why is this so much ceremony for something so simple?"

---

## Try it in 60 seconds

You only need Python 3.11+. One install, one command:

```bash
pip install "unilingua @ git+https://github.com/unaveragetech/unilingua"
unilingua --version
```

Write `hello.uni`:

```unilingua
for each name in ["Ada", "Grace", "Alan"]
    print "Hello, " + name + "!"
```

Then run it, check it, or turn it into another language and run that:

```bash
unilingua run hello.uni          # just run it
unilingua check hello.uni        # look for mistakes (--strict for more)
unilingua hello.uni js           # translate to JavaScript, run the result
unilingua hello.uni rust         # ...or Rust, Python, TypeScript, Java, C, C++
unilingua hello.uni c -o hello.c # keep the generated program at a path you choose
```

Without `-o`, the generated program goes to a fresh temporary build directory — nothing in your folder is created or overwritten, and a failed compile never runs a stale executable from an earlier program. Unknown flags are errors, not silently ignored.

Prefer clicking to typing? `pip install "unilingua[ide] @ git+https://github.com/unaveragetech/unilingua"`, then `unilingua ide` for the browser editor. (From an installed wheel the editor, run and check work; the Docs tab and docs-grounded AI tutor need a clone, since the docs ship in the repo and source distribution, not the wheel.)

Working from a clone instead works exactly as before — `python unilingua_interpreter.py examples/01_hello.uni run` — and the `examples/` and `showcase/` programs are in the repo (and in the source distribution).

---

## What it feels like

### You write plain things

```unilingua
total = 0
for i in 1 to 5
    total += i
print "total = " + total

repeat 3 times
    print "again"
```

Indentation closes a block, so you never type `END`. If you *like* the explicit, spelled-out style, that works too, and the two can be mixed freely:

```unilingua
DEFINE fibonacci(n: int) -> int
    IF n <= 1
        RETURN n
    ELSE
        RETURN CALL fibonacci WITH n - 1 + CALL fibonacci WITH n - 2
    END IF
END FUNCTION

print "fibonacci(10) = " + CALL fibonacci WITH 10
```

Keywords don't care about capital letters. `print`, `PRINT` and `Print` are the same word.

### Lists and objects behave the way you'd guess

If you hand a list to a function, the function works on *your* list, not a secret copy:

```unilingua
function double_all(xs: array[int])
    for i in 0 to LENGTH OF xs - 1
        SET xs[i] TO xs[i] * 2

nums = [1, 2, 3]
double_all(nums)
print nums          # [2, 4, 6]
```

Objects work the same way. Two names for one account are still one account:

```unilingua
acct = NEW Account WITH "Mina" AND 100
same = acct
CALL same.deposit WITH 10
print CALL acct.describe        # Mina has 110
```

### Numbers and text do the obvious thing

- `10 / 4` is `2.5`, always. Never a surprise `2`.
- `"Total: " + 5` is `"Total: 5"`. Plus joins text when text is involved, adds when it's all numbers.
- `3.0` prints as `3`. `true` prints as `true`. A list prints as `[1, 2, 3]`.
- `-7 % 3` is `2`, the way a clock works, not `-1`.
- Whole numbers are signed 64-bit, so `1 to 3000000` adds up correctly instead of wrapping around. JavaScript and TypeScript are the honest exception: their numbers are exact only up to ±(2^53 − 1), so Unilingua refuses a bigger literal there and errors if arithmetic would cross that line, instead of quietly rounding your answer.
- Mistakes are errors everywhere, the same errors: whole-number overflow, dividing by zero (decimals included — no infinity), and reading past the end of a list all stop the program on every target instead of printing a wrong value.
- `[1, 2] + [3]` is `[1, 2, 3]`. Powers are exact: `3 ** 34` prints `16677181699666569`, a negative runtime exponent (`n = -1`, then `2 ** n`) is `0.5`, and `2 ** 63` is an overflow error instead of a rounded approximation, on every target.
- Types you write are promises Unilingua keeps: `x: int` rejects `1.5` (and `1.0`) at assignment, call, return and append, everywhere. Positions and range bounds must be whole numbers too — `xs[1.5]` is an error, never `undefined` or a silent truncation.
- A `number` remembers whether it is whole or decimal — even in JavaScript, where `3` and `3.0` are normally the same value — so `n: number = 3.0` can never sneak into an `int`. And an `array[int]` keeps its promise through every alias: `ys = xs` then `append 3.5 to ys` is an error everywhere, while widening to `array[float]` copies the list instead of quietly sharing it.

---

## How it compares

The same program in six languages, run and checked to print identical output (full side-by-side in [Syntax compared](docs/SYNTAX_COMPARED.md)):

![Source size for the sum program](docs/img/size_sum.svg)

Unilingua is about as short as Python and JavaScript and roughly half the size of Java or C, but the real saving is what you *don't* have to remember: wrappers, types, casts, format codes and memory.

## The deeper idea: one meaning, many languages

Most "compile to X" tools give you a rough translation and wish you luck. Unilingua makes a stronger promise:

> **A Unilingua program means exactly one thing, and every target must agree with it.**

So Unilingua keeps one reference answer (its own interpreter), and a **conformance suite** of 99 small programs that check every language, on every push, against that answer — plus a fuzzer (`python tools/fuzz.py`) that generates random programs, functions and classes included, and holds every target to the same answer. Division, text joining, negative remainders, how a list is printed, whether two variables share an object. All of it. Today:

| target | passes |
|---|---|
| Python | 99 / 99 |
| JavaScript | 94 / 94 |
| TypeScript | 94 / 94 |
| Java | 96 / 96 |
| Rust | 96 / 96 |
| C | 96 / 96 |
| C++ | 96 / 96 |

(Three of the 99 use Python-only features like pointers and dictionaries, so the other targets skip them; two boundary cases use full 64-bit literals that JavaScript/TypeScript refuse by design.)

That is why writing Unilingua is calm. You describe the idea once; the details that differ between languages (how Rust wants ownership spelled, how C wants memory managed, what Java does with a decimal) are Unilingua's problem, not yours.

Here is the same `grade` function after Unilingua has translated it:

<table>
<tr><th>JavaScript</th><th>Rust</th></tr>
<tr><td>

```js
function grade(score) {
    if ((score >= 90)) {
        return "A";
    } else if ((score >= 80)) {
        return "B";
    } else {
        return "Keep going";
    }
}
```

</td><td>

```rust
fn grade(mut score: i64) -> String {
    if ((score >= 90)) {
        return String::from("A");
    } else if ((score >= 80)) {
        return String::from("B");
    } else {
        return String::from("Keep going");
    }
}
```

</td></tr>
</table>

Unilingua works out the types for you (`score` is a whole number, the result is text), so you only write types where they help you read.

Read more on how this works, without the jargon, in [How Unilingua works](docs/HOW_UNILINGUA_WORKS.md).

---

## Where to go next

| If you want to... | Read |
|---|---|
| Hear it talked through, edges included | [The Blue Paper](docs/BLUE_PAPER.md) |
| Understand *why* Unilingua is shaped this way | [Why Unilingua](docs/WHY_UNILINGUA.md) |
| See Unilingua side by side with Python, JS, Java, Rust, C | [Syntax compared](docs/SYNTAX_COMPARED.md) |
| See the idea behind the translation | [How Unilingua works](docs/HOW_UNILINGUA_WORKS.md) |
| Learn the language step by step | [User guide](docs/UNILINGUA_USER_GUIDE.md) |
| Look up every keyword | [Language reference](docs/UNILINGUA_LANGUAGE.md) |
| Understand types | [Type system](docs/UNILINGUA_TYPE_SYSTEM.md) |
| See what each target supports | [Support matrix](docs/LANGUAGE_SUPPORT_MATRIX.md) |
| Read real programs | [`examples/`](examples/README.md) and [`showcase/`](showcase/README.md) |
| Use the editor | [IDE guide](docs/IDE_FEATURES_AND_WORKFLOW.md) |

## Project layout

```
unilingua_cli.py            the `unilingua` command (run / check / setup / ide)
unilingua_interpreter.py    the reader, the checker, and the reference interpreter
unilingua_expr.py           how expressions like  a + b * 2  are understood
unilingua_typer.py          figures out what is a number, text, list or object
unilingua_codegen*.py       the translators for each target language
examples/               small, friendly programs with their output
showcase/               a tour from beginner to advanced
tests/                  unit tests and the conformance suite
tools/conformance.py    the "do all languages agree?" checker
tools/fuzz.py           random programs, same question
docs/                   everything written down
ide/                    a small browser editor
```

## Run the tests

```bash
pip install -e ".[dev]"
python -m pytest tests -q --ignore=tests/test_conformance.py
python tools/conformance.py          # the matrix above
python tools/fuzz.py --count 60      # random programs, every target
```

The conformance run needs the compilers for the targets you want to check (Node, a JDK, gcc/g++). Verification fails closed: a missing compiler, a skipped check or a short count is a failure, not a pass — pass `--allow-skip` only when you deliberately want to tolerate a missing toolchain. The same goes for the fuzzer: `--count 0` verifies nothing and is an error.

### One-step setup: no hunting for compilers

Unilingua can write seven languages, and running them needs their compilers. You don't go and find those yourself. One command (or a double-click on `setup_unilingua.bat` on Windows) gets the computer ready:

```bash
unilingua setup                      # fetch whatever is missing
unilingua setup --check              # just show what is ready
unilingua setup rust java            # only some of them
```

(In a clone, `python setup_unilingua.py` does the same thing.)

| Piece | What it's for | Where it lives |
|---|---|---|
| Rust | the `rust` target | `toolchain/` (inside the project) |
| Node.js + TypeScript | the `js` and `ts` targets | `toolchain/` |
| a JDK | the `java` target | `toolchain/` |
| gcc / g++ (Windows) | the `c` and `cpp` targets | `toolchain/` (on Linux/macOS Unilingua uses your system compiler) |

Everything is the official build, downloaded into a `toolchain/` folder next to the code (or a per-user cache if the install directory is read-only; `UNILINGUA_TOOLCHAIN_DIR` overrides). **Every download is verified against the publisher's own SHA-256** — rustup's published checksum, Node's `SHASUMS256.txt`, Adoptium's package checksum, the GitHub asset digest for MinGW — and a mismatch aborts the install instead of unpacking something untrusted. Nothing is installed system-wide, and your `PATH` is never changed: Unilingua finds its own copies each time it starts. Rust is also fetched on its own the first time you run the `rust` target without it. Set `UNILINGUA_NO_DOWNLOAD=1` to turn downloads off.

The compilers are downloaded rather than stored in git because they are far bigger than GitHub allows in a repository (a single Rust library file is over 100 MB). The Python target and the interpreter need none of this.

## Honest limits

Unilingua is young. It is aimed at small, clear programs, not at replacing a language for big systems. `IMPORT`, pointers (`ADDRESS OF`, `DEREF`), slices and dictionaries only run in the interpreter and the Python target for now. Functions can read global variables but not change them (return the new value instead), and `check --strict` will tell you when you try.

## Contributing

Ideas, bug reports and new example programs are very welcome. The easiest way to help is to write a small `.uni` program that surprises you, and add it to `tests/conformance/`. If any language disagrees with the interpreter, the tool will show you exactly where.

## License

Unilingua is released under the [SDUC License v1.1](LICENSE) (Small Developer Use Clause): free for personal, educational, open-source and small non-commercial use, with attribution required for commercial use. It is source-available rather than OSI open source, so please read the license for the details.
