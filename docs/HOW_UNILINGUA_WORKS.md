# How Unilingua works

A short, friendly tour of what happens between your words and a running program. No compiler theory needed.

## 1. Unilingua reads your program

Unilingua goes line by line. First it tidies the friendly forms into the plain ones: `x = 5` becomes `SET x TO 5`, an indented block gets its `END`, `repeat 3 times` becomes a loop. After this step there is only one way each thing is written, which makes everything after it simpler and more reliable.

## 2. Unilingua understands the little formulas

Inside a line there are formulas, like `price * count + 1` or `CALL grade WITH s`. Unilingua has a proper reader for these (it knows that `*` goes before `+`, that brackets win, that `AND` between two arguments separates them). The result is a small tree of meaning, not a string of characters.

This is the quiet hero. Because the meaning is a tree, the same formula can be:

- *run* by the interpreter,
- *checked* for mistakes,
- *translated* into any language,

and all three agree because they started from the same tree.

## 3. Unilingua works out what everything is

Unilingua looks at the whole program and works out which things are whole numbers, decimals, text, true/false, lists (of what?) and objects. You only write types where you want to. If you call `grade(95)`, Unilingua learns that `score` is a number. If you append `4` to an empty list, it learns the list holds numbers.

This matters for languages like Rust, Java and C that insist on knowing. In Unilingua you just write the idea and the types come along.

## 4. Unilingua runs it, or translates it

- **Run:** the interpreter walks the tree and does what it says. This is the *reference*: the definition of what your program means.
- **Translate:** a separate translator for each target language walks the same tree, using the types it found, and writes ordinary code in that language.

Each translator has to solve the same quiet problems in its own way. A few examples:

| Unilingua promises | JavaScript | Rust | C |
|---|---|---|---|
| a list passed to a function is shared | already true | wrapped in a shared box | a pointer to one list |
| `10 / 4` is `2.5` | already true | converts to decimals first | converts to decimals first |
| `-7 % 3` is `2` | small helper function | small helper function | small helper function |
| text + number joins | automatic | built with `format!` | built by a small joiner |

Unilingua only adds a helper function to the output if your program really uses it, so the generated code stays small and readable.

## 5. Unilingua proves they agree

The part we are proudest of. In `tests/conformance/` live 75 tiny programs, each aimed at one idea: division, negative remainders, a function that changes a list, an object holding a list, a method that reads a global value. A tool (`python tools/conformance.py`) runs every program through the interpreter and through every target language, then compares the output line by line.

If a language disagrees, the tool shows exactly which program and which line. Nothing is "close enough". That is how Unilingua can honestly say that the same program does the same thing in seven languages.

## Why one reference matters

Without a single source of truth, every translator slowly drifts, and nobody can say who is right. With one, the question *"what should this do?"* always has an answer: ask the interpreter. When a target disagrees, the target is wrong, and the fix is clear.

That is the deeper idea behind Unilingua. It's not just a friendlier syntax. It's a promise that the words you write mean one thing, wherever they end up.
