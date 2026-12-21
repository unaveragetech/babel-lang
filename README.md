![Unilingua: write a program once, in plain English-like syntax. Every target has to give the same answer.](docs/img/banner.svg)

I'm Jesse. I built this because I kept writing the same small program in
different languages and getting slightly different answers each time.
`10 / 4` is `2` in one place and `2.5` in another. `-7 % 3` depends on
who you ask. In Python, `True == 1`. None of these are bugs, exactly.
They're just seven languages quietly disagreeing about what the symbols
mean, and you find out when something breaks.

Unilingua is my attempt at a truce. You write a program once, in syntax
that's close to plain English, and it can run in my interpreter or get
translated into Python, JavaScript, TypeScript, Java, Rust, C, or C++.
The point isn't the translation. The point is that all of them have to
give the same answer, including when the answer is an error.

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

![The same program run in the interpreter, as JavaScript, and as Rust](docs/img/terminal.png)

That screenshot is a real run. The Rust version is the interesting one
to me, because nobody writes Rust like this on purpose:

```rust
fn grade(mut score: i64) -> String {
    if ((score >= 90)) {
        return String::from("A");
    } else if ((score >= 80)) {
        return String::from("B");
    } else {
        return String::from("Keep going");
    }
    panic!("function `grade` ended without RETURN");
}
```

It's ugly and it's correct, and I'd rather have that trade than the
other way around. (There's a runtime prelude above it that handles
printing lists and sharing objects. Generated code is not the product.
The agreement between targets is the product.)

## Try it

You need Python 3.11 or newer. It's not on PyPI yet, so install from
GitHub:

```bash
pip install "unilingua @ git+https://github.com/unaveragetech/unilingua"
```

Save the `grade` program above as `grades.uni`, then:

```bash
unilingua run grades.uni
unilingua grades.uni rust
```

Other things worth poking:

```bash
unilingua check hello.uni        # look for mistakes (--strict for more)
unilingua hello.uni js           # translate to JavaScript and run that
unilingua hello.uni c -o hello.c # keep the generated C
unilingua setup                  # fetch missing compilers, checksum-verified
unilingua ide                    # browser editor (needs the [ide] extra)
```

Targets are `python js ts java rust c cpp`. If a compiler is missing,
the conformance check fails instead of quietly skipping. I learned that
one the hard way: an early version reported green while a stale
executable from a previous build did all the passing.

## How I know the targets agree

Mostly, I don't trust myself, so there's a machine that checks. The
interpreter is the reference. A conformance suite of small programs
(99 of them at 0.6.0) runs on every target and diffs the output, which
comes to 671 checks. A fuzzer generates random programs and does the
same. CI runs all of it on every push, with sanitizers on the C and C++
output.

![Diagram: your program goes to the interpreter, which is the reference answer, then through the typer to seven targets, with the conformance suite and fuzzer checking them](docs/img/architecture.svg)

On top of that, I ran six rounds of outside expert review. I would
bundle the whole repo, hand it over, and get back a list of ways it was
wrong. Every round came back "conditional pass," which is a polite way
of saying *not yet*. Some of what those rounds caught:

- `true == 1` was `true` on some targets, because Python and JavaScript
  both think that's fine. Booleans are their own type now, everywhere,
  and bool arithmetic is an error instead of a party trick.
- JavaScript numbers stop being exact past 2^53 − 1, so a big integer
  literal would silently round. Now the JS and TS targets refuse those
  literals out loud. A loud refusal beats a quiet wrong answer.
- Equality between lists of different numeric types, `RANGE` used as a
  value, dynamic range bounds at 64-bit extremes. The kind of edge you
  only find when someone is being paid in spite to look for it.

The findings got fixed and added to the suite, so the suite is partly a
museum of my mistakes. That's fine. That's what it's for.

![Conformance checks at 0.6.0: Python 99/99, JavaScript and TypeScript 94/99, Java, Rust, C and C++ 96/99, 671 checks all agreeing](docs/img/conformance.svg)

## The language, briefly

Keywords don't care about case. Indentation closes blocks. There's also
a spelled-out style (`DEFINE ... END FUNCTION`) if you prefer your code
to look like it was written in 1985, and you can mix the two. Types are
optional most of the time; write them where they help a reader. When you
do write one, it's checked everywhere, so `x: int = 1.5` is rejected on
assignment, on a call, on return, and on append. Lists are shared, so a
function that receives your list is working on your list, not a copy it
made behind your back.

Division always gives a decimal. Remainder follows the clock, so
`-7 % 3` is `2`. Integer powers are exact and overflow is an error.
`+` adds numbers and joins text. If any of that sounds like a decision
you'd argue with, good, it's a decision, and it's written down in the
[language reference](docs/UNILINGUA_LANGUAGE.md) instead of being
whatever the host language felt like doing that day.

## Honest limits

This is version 0.6.0 and it's aimed at small, clear programs. I would
not build a bank on it.

- `IMPORT`, pointers, slices, and dictionaries only run in the
  interpreter and the Python target.
- Functions can read globals but can't change them. Return the new
  value.
- JavaScript and TypeScript numbers are exact only to ±(2^53 − 1).
  Bigger literals get refused there, as mentioned above.
- Not on PyPI yet.
- The license is SDUC 1.1, source-available. It is not OSI open
  source, and I'd rather say that plainly than let you find out later.

It used to be called Babel Lang. That name collided with the JavaScript
Babel compiler and made the project invisible in search, so 0.6.0
renamed it. Old `.bbl` files still run.

## Where to read more

- [Blue Paper](docs/BLUE_PAPER.md) is the long version of this page,
  edges included.
- [User guide](docs/UNILINGUA_USER_GUIDE.md) teaches it step by step.
- [Syntax compared](docs/SYNTAX_COMPARED.md) puts it next to other
  languages.
- [Support matrix](docs/LANGUAGE_SUPPORT_MATRIX.md) says what each
  target can and can't do.
- [Examples](examples/README.md) and the [showcase](showcase/README.md)
  are real programs.

## Tests

![Conformance programs by release: 57 early, then 81, 84, 90, 93, and 99 at 0.6](docs/img/growth.svg)

```bash
pip install -e ".[dev]"
python -m pytest tests -q --ignore=tests/test_conformance.py
python tools/conformance.py
python tools/fuzz.py --count 60
```

If you write a small `.uni` program that surprises you, add it to
`tests/conformance/`. If a target disagrees with the interpreter, the
tool shows you where. That's the most useful contribution there is.

## License

[SDUC License v1.1](LICENSE): free for personal, educational,
open-source, and small non-commercial use; attribution required for
commercial use.
