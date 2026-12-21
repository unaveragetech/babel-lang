<p align="center"><img src="docs/img/banner.svg" alt="Unilingua: a programming language you can read out loud" width="100%"></p>

<p align="center">
<a href="https://github.com/unaveragetech/unilingua/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/unaveragetech/unilingua/actions/workflows/ci.yml/badge.svg"></a>
<img alt="Version 0.6.0" src="https://img.shields.io/badge/version-0.6.0-7c3aed">
<img alt="7 targets" src="https://img.shields.io/badge/compiles%20to-7%20languages-2563eb">
<img alt="Conformance 671/671" src="https://img.shields.io/badge/conformance-671%2F671-16a34a">
<a href="LICENSE"><img alt="License SDUC 1.1" src="https://img.shields.io/badge/license-SDUC%201.1-6d28d9"></a>
</p>

# Write the idea once. Run it in seven languages.

**Unilingua is a programming language you can read out loud** — then translate into real **Python · JavaScript · TypeScript · Java · Rust · C · C++** that behaves the same in all of them.

No semicolons to forget. No braces to match. No ceremony before you can print "hello".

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

> Renamed in 0.6.0 from Babel Lang (it collided with the JavaScript Babel compiler). `.uni` is the extension; legacy `.bbl` still works. See [CHANGELOG](CHANGELOG.md).

---

## Try it in 60 seconds

Needs Python 3.11+.

```bash
pip install "unilingua @ git+https://github.com/unaveragetech/unilingua"
unilingua --version
```

`hello.uni`:
```unilingua
for each name in ["Ada", "Grace", "Alan"]
    print "Hello, " + name + "!"
```

```bash
unilingua run hello.uni           # run it
unilingua check hello.uni         # check for mistakes (--strict for more)
unilingua hello.uni js            # translate to JavaScript and run that
unilingua hello.uni rust          # ...or python / ts / java / c / cpp
unilingua hello.uni c -o hello.c  # keep the generated program
unilingua ide                     # browser editor (pip install "unilingua[ide] @ git+https://github.com/unaveragetech/unilingua")
unilingua setup                   # fetch missing compilers, SHA-256 verified, nothing system-wide
```

---

## Why it feels different

| You write | Unilingua guarantees |
|---|---|
| `10 / 4` | `2.5`, always — never a surprise `2` |
| `"Total: " + 5` | `"Total: 5"` — plus joins text, adds numbers |
| `-7 % 3` | `2`, the way a clock works |
| `3 ** 34` | `16677181699666569`, exact — overflow is an error, not a rounding |
| `x: int = 1.5` | rejected everywhere: assignment, call, return, append |
| a list passed to a function | the function works on *your* list, not a secret copy |
| a mistake | the **same error on every target** — no silent wrong answers |

Keywords ignore case (`print` = `PRINT`), indentation closes blocks, and the spelled-out style (`DEFINE … END FUNCTION`) works too, mixed freely.

![Source size comparison](docs/img/size_sum.svg)

About as short as Python and JavaScript, roughly half the size of Java or C — and the real saving is what you don't have to remember: wrappers, casts, format codes, memory. [Full side-by-side →](docs/SYNTAX_COMPARED.md)

---

## One meaning, many languages — enforced, not promised

Most "compile to X" tools give you a rough translation and wish you luck. Unilingua keeps one reference answer — its own interpreter — and holds every target to it on every push.

![Conformance matrix](docs/img/conformance.svg)

![How parity is enforced](docs/img/architecture.svg)

![Conformance growth](docs/img/growth.svg)

Division, text joining, negative remainders, list printing, shared objects, error behaviour — all of it, plus a fuzzer that generates random programs and holds every target to the same answer. Verification **fails closed**: a missing compiler or skipped check is a failure, not a pass.

The same `grade` function, translated for you (types inferred — you only write them where they help you read):

<table><tr><th>JavaScript</th><th>Rust</th></tr><tr><td>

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

</td></tr></table>

---

## Honest limits

Unilingua is young (0.6.0) and aimed at small, clear programs — not big systems. Six expert review rounds, all conditional passes; findings get fixed, not hidden.

- `IMPORT`, pointers, slices and dictionaries run only in the interpreter and Python target.
- Functions can read globals but not change them (return the new value).
- JavaScript/TypeScript numbers are exact only to ±(2^53 − 1); Unilingua refuses bigger literals there instead of rounding.
- Not on PyPI yet — install from GitHub as above.
- License is SDUC 1.1, source-available, not OSI open source.

---

## Go deeper

| Want | Read |
|---|---|
| The story, edges included | [Blue Paper](docs/BLUE_PAPER.md) |
| Why it's shaped this way | [Why Unilingua](docs/WHY_UNILINGUA.md) |
| Side by side with other languages | [Syntax compared](docs/SYNTAX_COMPARED.md) |
| How translation works | [How Unilingua works](docs/HOW_UNILINGUA_WORKS.md) |
| Learn it step by step | [User guide](docs/UNILINGUA_USER_GUIDE.md) |
| Every keyword | [Language reference](docs/UNILINGUA_LANGUAGE.md) |
| What each target supports | [Support matrix](docs/LANGUAGE_SUPPORT_MATRIX.md) |
| Real programs | [Examples](examples/README.md) · [Showcase](showcase/README.md) |

## Run the tests

```bash
pip install -e ".[dev]"
python -m pytest tests -q --ignore=tests/test_conformance.py
python tools/conformance.py     # the 671-check matrix
python tools/fuzz.py --count 60 # random programs, every target
```

## Contributing

Write a small `.uni` program that surprises you and add it to `tests/conformance/`. If any language disagrees with the interpreter, the tool shows you exactly where.

## License

[SDUC License v1.1](LICENSE): free for personal, educational, open-source and small non-commercial use; attribution required for commercial use.
