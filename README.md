<p align="center">
  <img src="docs/img/banner.svg" alt="Babel: a programming language you can read out loud" width="100%">
</p>

<p align="center">
  <a href="https://github.com/unaveragetech/babel-lang/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/unaveragetech/babel-lang/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: SDUC 1.1" src="https://img.shields.io/badge/license-SDUC%201.1-6d28d9"></a>
  <img alt="Python 3" src="https://img.shields.io/badge/runs%20on-Python%203-3776ab?logo=python&logoColor=white">
  <img alt="7 targets" src="https://img.shields.io/badge/compiles%20to-7%20languages-2563eb">
  <img alt="Conformance 70/70" src="https://img.shields.io/badge/conformance-70%2F70%20per%20target-16a34a">
  <img alt="Syntax: English-like" src="https://img.shields.io/badge/syntax-English--like-f59e0b">
  <a href="docs/BABEL_USER_GUIDE.md"><img alt="Docs" src="https://img.shields.io/badge/docs-read%20the%20guide-0ea5e9"></a>
</p>

<p align="center">
  <b>Write the idea once.</b> Run it, or turn it into
  <code>Python</code> · <code>JavaScript</code> · <code>TypeScript</code> · <code>Java</code> · <code>Rust</code> · <code>C</code> · <code>C++</code>
</p>

<p align="center">
  <a href="#try-it-in-60-seconds">Quick start</a> ·
  <a href="docs/BLUE_PAPER.md">Blue Paper</a> ·
  <a href="docs/WHY_BABEL.md">Why Babel</a> ·
  <a href="docs/SYNTAX_COMPARED.md">Compared to other languages</a> ·
  <a href="docs/BABEL_USER_GUIDE.md">Guide</a> ·
  <a href="examples/README.md">Examples</a>
</p>

---

**A programming language you can read out loud.**

```babel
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

Babel is built around one idea: **a program should say what you mean, in words you already know, and nothing more.** No semicolons to forget, no braces to match, no type gymnastics before you can print "hello". Then, once your idea works, the same program can be turned into real **Python, JavaScript, TypeScript, Java, Rust, C or C++** and behaves the same in all of them.

It is a language for learning, for sketching ideas, and for anyone who has ever thought "why is this so much ceremony for something so simple?"

---

## Try it in 60 seconds

You only need Python 3.

```powershell
git clone https://github.com/unaveragetech/babel-lang.git
cd babel-lang
python babel_interpreter.py examples/01_hello.bbl run
```

Run any program, or turn it into another language:

```powershell
python babel_interpreter.py examples/04_grades.bbl run      # just run it
python babel_interpreter.py examples/04_grades.bbl js       # write output.js
python babel_interpreter.py examples/04_grades.bbl rust     # write output.rs
python babel_interpreter.py examples/04_grades.bbl check    # look for mistakes
```

There is also a small browser IDE if you prefer clicking to typing: `pip install -r requirements-ide.txt`, then `python start_ide.py`.

---

## What it feels like

### You write plain things

```babel
total = 0
for i in 1 to 5
    total += i
print "total = " + total

repeat 3 times
    print "again"
```

Indentation closes a block, so you never type `END`. If you *like* the explicit, spelled-out style, that works too, and the two can be mixed freely:

```babel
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

```babel
function double_all(xs: array[int])
    for i in 0 to LENGTH OF xs - 1
        SET xs[i] TO xs[i] * 2

nums = [1, 2, 3]
double_all(nums)
print nums          # [2, 4, 6]
```

Objects work the same way. Two names for one account are still one account:

```babel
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
- Whole numbers are 64-bit on every compiled target, so `1 to 3000000` adds up correctly instead of wrapping around.

---

## How it compares

The same program in six languages, run and checked to print identical output (full side-by-side in [Syntax compared](docs/SYNTAX_COMPARED.md)):

![Source size for the sum program](docs/img/size_sum.svg)

Babel is about as short as Python and JavaScript and roughly half the size of Java or C, but the real saving is what you *don't* have to remember: wrappers, types, casts, format codes and memory.

## The deeper idea: one meaning, many languages

Most "compile to X" tools give you a rough translation and wish you luck. Babel makes a stronger promise:

> **A Babel program means exactly one thing, and every target must agree with it.**

So Babel keeps one reference answer (its own interpreter), and a **conformance suite** of 73 small programs that check every language, every day, against that answer. Division, text joining, negative remainders, how a list is printed, whether two variables share an object. All of it. Today:

| target | passes |
|---|---|
| Python | 73 / 73 |
| JavaScript | 70 / 70 |
| TypeScript | 70 / 70 |
| Java | 70 / 70 |
| Rust | 70 / 70 |
| C | 70 / 70 |
| C++ | 70 / 70 |

(Three of the 73 use Python-only features like pointers and dictionaries, so the other targets skip them.)

That is why writing Babel is calm. You describe the idea once; the details that differ between languages (how Rust wants ownership spelled, how C wants memory managed, what Java does with a decimal) are Babel's problem, not yours.

Here is the same `grade` function after Babel has translated it:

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
fn grade(mut score: i32) -> String {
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

Babel works out the types for you (`score` is a whole number, the result is text), so you only write types where they help you read.

Read more on how this works, without the jargon, in [How Babel works](docs/HOW_BABEL_WORKS.md).

---

## Where to go next

| If you want to... | Read |
|---|---|
| Hear it talked through, edges included | [The Blue Paper](docs/BLUE_PAPER.md) |
| Understand *why* Babel is shaped this way | [Why Babel](docs/WHY_BABEL.md) |
| See Babel side by side with Python, JS, Java, Rust, C | [Syntax compared](docs/SYNTAX_COMPARED.md) |
| See the idea behind the translation | [How Babel works](docs/HOW_BABEL_WORKS.md) |
| Learn the language step by step | [User guide](docs/BABEL_USER_GUIDE.md) |
| Look up every keyword | [Language reference](docs/BABEL_LANGUAGE.md) |
| Understand types | [Type system](docs/BABEL_TYPE_SYSTEM.md) |
| See what each target supports | [Support matrix](docs/LANGUAGE_SUPPORT_MATRIX.md) |
| Read real programs | [`examples/`](examples/README.md) and [`showcase/`](showcase/README.md) |
| Use the editor | [IDE guide](docs/IDE_FEATURES_AND_WORKFLOW.md) |

## Project layout

```
babel_interpreter.py    the reader, the checker, and the reference interpreter
babel_expr.py           how expressions like  a + b * 2  are understood
babel_typer.py          figures out what is a number, text, list or object
babel_codegen*.py       the translators for each target language
examples/               small, friendly programs with their output
showcase/               a tour from beginner to advanced
tests/                  unit tests and the conformance suite
tools/conformance.py    the "do all languages agree?" checker
docs/                   everything written down
ide/                    a small browser editor
```

## Run the tests

```powershell
python -m pytest tests -q
python tools/conformance.py          # the matrix above
```

The conformance run needs the compilers for the targets you want to check (Node, a JDK, gcc/g++). Targets whose tools aren't installed are skipped.

### One-step setup: no hunting for compilers

Babel can write seven languages, and running them needs their compilers. You don't go and find those yourself. One command (or a double-click on `setup_babel.bat` on Windows) gets the computer ready:

```powershell
python setup_babel.py            # fetch whatever is missing
python setup_babel.py --check    # just show what is ready
python setup_babel.py rust java  # only some of them
```

| Piece | What it's for | Where it lives |
|---|---|---|
| Rust | the `rust` target | `toolchain/` (inside the project) |
| Node.js + TypeScript | the `js` and `ts` targets | `toolchain/` |
| a JDK | the `java` target | `toolchain/` |
| gcc / g++ (Windows) | the `c` and `cpp` targets | `toolchain/` (on Linux/macOS Babel uses your system compiler) |

Everything is the official build, downloaded into a `toolchain/` folder next to the code. Nothing is installed system-wide, and your `PATH` is never changed: Babel finds its own copies each time it starts. Rust is also fetched on its own the first time you run the `rust` target without it. Set `BABEL_NO_DOWNLOAD=1` to turn downloads off.

The compilers are downloaded rather than stored in git because they are far bigger than GitHub allows in a repository (a single Rust library file is over 100 MB). The Python target and the interpreter need none of this.

## Honest limits

Babel is young. It is aimed at small, clear programs, not at replacing a language for big systems. `IMPORT`, pointers (`ADDRESS OF`, `DEREF`), slices and dictionaries only run in the interpreter and the Python target for now. Functions can read global variables but not change them (return the new value instead), and `check --strict` will tell you when you try.

## Contributing

Ideas, bug reports and new example programs are very welcome. The easiest way to help is to write a small `.bbl` program that surprises you, and add it to `tests/conformance/`. If any language disagrees with the interpreter, the tool will show you exactly where.

## License

Babel is released under the [SDUC License v1.1](LICENSE) (Small Developer Use Clause): free for personal, educational, open-source and small non-commercial use, with attribution required for commercial use. It is source-available rather than OSI open source, so please read the license for the details.
