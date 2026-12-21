# The Unilingua Blue Paper

A white paper explains a system. A blue paper talks it over. This one is a conversation about Unilingua: what it is like to write, why the syntax looks the way it does, what happens underneath, and where the edges are.

The two voices are **the Newcomer**, who has written some code in other languages and is suspicious, and **the Builder**, who answers plainly.

---

## 1. "Why another language?"

**Newcomer:** There are hundreds of languages. What is this one for?

**Builder:** For the gap between having an idea and seeing it run. Most of what trips people up at the start is not the idea. It's the punctuation, the wrappers, and rules nobody mentioned.

**Newcomer:** Python already fixed most of that.

**Builder:** Much of it, and Unilingua owes it a lot. Two differences. First, Unilingua also accepts a spelled-out style that reads like instructions. Second, a Unilingua program can become JavaScript, TypeScript, Java, Rust, C or C++ as well as Python, and it is tested to print the same thing in each.

## 2. "What does writing it feel like?"

**Builder:** Like writing instructions for a patient person.

```unilingua
scores = [95, 82, 40]
total = 0
for each s in scores
    total += s
print "Average: " + total / LENGTH OF scores
```

**Newcomer:** It looks like pseudocode.

**Builder:** That's the aim. The difference from pseudocode is that it runs.

**Newcomer:** How does it feel next to Java?

**Builder:** In Java you first build the room you're going to stand in: a class, then `main`, then types on everything. In Unilingua you're already standing in it. Next to C, you never ask who frees a list or how long it is. Next to Rust, you never argue about who owns a value; Unilingua handles that when it translates. The cost is that you also give up the control those languages offer. Unilingua doesn't let you choose a 32-bit integer or decide when memory is released.

**Newcomer:** And next to JavaScript?

**Builder:** Fewer surprises. There is one equality, and `-7 % 3` is `2`.

[The side-by-side page](SYNTAX_COMPARED.md) shows the same programs in six languages.

## 3. "Why does the syntax look like this?"

### Indentation instead of braces or END

**Builder:** You already indent code so a human can see its shape. Asking you to also write `{` `}` or `END IF` says the same thing twice.

**Newcomer:** But I saw `END FUNCTION` in some examples.

**Builder:** That is the explicit style, and it still works. Indentation is the friendly way. Behind the scenes Unilingua adds the `END` lines for you, so there is only one real grammar.

### Two ways to say one thing

```unilingua
x = 5                 SET x TO 5
x += 1                ADD 1 TO x
greet("Ada")          CALL greet WITH "Ada"
for i in 1 to 5       FOR i IN RANGE 1 TO 5
repeat 3 times        (a counted loop you don't have to name)
```

**Newcomer:** Isn't two ways a mistake? Languages usually want one.

**Builder:** It's a fair criticism. The spelled-out forms came first and are lovely for a first lesson: `ADD score TO total` needs no explanation. The short forms are what you want after a week. Since the short ones are rewritten into the long ones before anything else happens, they can't drift apart in meaning.

### `AND` between arguments

**Newcomer:** `CALL add WITH 2 AND 3`. But `and` is also logic.

**Builder:** It reads well, and it is the one place where English is genuinely ambiguous. In a `CALL ... WITH`, `AND` separates arguments. If you want logic inside an argument, put it in brackets, or use the bracket form: `add(2, 3)`.

### `=` means "is equal to"

**Builder:** `if x = 5` is how people write it on paper. `==` works too. Inside an `if`, `=` can only be a question; on a line of its own, `x = 5` is an instruction. Position tells them apart.

### Ranges include both ends

**Builder:** `for i in 1 to 3` visits 1, 2 and 3. Ask anyone to count from one to three and they say three numbers. Programmers are the only people who stop at two.

**Newcomer:** But list positions start at 0.

**Builder:** They do, so walking a list by position is `0 to LENGTH OF xs - 1`. That is the price of following both habits, and it's why `for each x in xs` exists. Use it whenever you don't need the position.

### Numbers and text

**Builder:** `/` always gives the true answer, so `10 / 4` is `2.5`. `+` joins when either side is text, and adds when both are numbers. A whole decimal prints as `3`, not `3.0`.

### Types you don't have to write

**Newcomer:** Rust needs types. Where do they come from?

**Builder:** Unilingua reads the whole program first. If you call `grade(95)`, then `score` is a whole number. If you append text to an empty list, it is a list of text. You may write `score: int` where it helps a reader.

**Newcomer:** What if it can't tell?

**Builder:** Then a translation can fail even though the program runs. Adding a type annotation is the fix. This mostly happens with lists that start empty and are never filled.

## 4. "What happens when I run it?"

**Builder:** Four steps.

1. **Tidy.** Friendly forms become core statements.
2. **Understand.** Each formula becomes a tree, so `2 + 3 * 4` has one meaning.
3. **Infer.** Unilingua works out what every name holds.
4. **Run or translate.** The interpreter walks the tree, or a translator writes code in another language from the same tree.

**Newcomer:** Who is right when they disagree?

**Builder:** The interpreter. It is the definition. A target that disagrees has a bug. There are 90 small programs in the conformance suite, plus a generator that writes random ones (`python tools/fuzz.py`) and compares all seven routes.

## 5. "Are lists copied when I pass them around?"

```unilingua
a = [1, 2]
b = a
append 3 to b
print a          COMMENT [1, 2, 3]
print a = b      COMMENT true
```

**Builder:** No. A list or object is one thing that can have several names. Comparing two lists with `=` asks whether they hold the same values. Comparing two objects asks whether they are the same object.

**Newcomer:** Can a function change my variables?

**Builder:** It can change what is *inside* a list or object you give it. It cannot reassign a global: `t = t + 1` inside a function makes a local copy. That surprises people, so `check --strict` points at the line:

```
`t` is a global; changing it inside a function only changes a separate copy. RETURN the new value and set it outside instead
```

## 6. "What happens at the edges?"

This is the part most language tours skip. Unilingua has one **error contract**:
the same mistake stops the program on every target. The message wording may
differ; silently printing a wrong value may not happen.

**Newcomer:** Dividing by zero?

**Builder:** An error, everywhere — whole numbers and decimals alike. There
is no infinity answer. The same goes for remainder by zero and zero raised
to a negative power.

**Newcomer:** Very large numbers?

**Builder:** Whole numbers are signed 64-bit. Arithmetic that would leave
that range — `+`, `-`, `*`, `**`, negating the smallest value — is an
overflow error on every target, checked in the generated code (C and C++
use the compiler's overflow builtins, never undefined wrap-around).
JavaScript and TypeScript are the honest exception: their numbers are exact
only up to ±(2^53 − 1), so a bigger literal is refused when translating,
and arithmetic that would cross that line errors at run time instead of
rounding. Decimal results must stay finite; an infinite or not-a-number
result is an error too.

**Newcomer:** Reading past the end of a list?

**Builder:** An error, everywhere — including JavaScript and TypeScript
with a plain written position like `xs[7]`. No "undefined" leaks through.

**Newcomer:** `xs[-1]`?

**Builder:** The last item, on every target. `-2` is the one before it, and it works for writing (`SET xs[-1] TO 9`) and for text. It reads the way people talk: "the last one". (The low-level `MEM_GET`/`MEM_SET` buffers are different: their positions start at 0 and negative is out of range.)

**Newcomer:** Emoji and accented letters?

**Builder:** `LENGTH OF` and `s[i]` count characters, not bytes, on every target.

**Newcomer:** Adding true and false? Is `true` equal to `1`?

**Builder:** No, and no. Booleans are a distinct type from numbers, on
every target. `true == 1` is `false`, `1 in [true]` is `false`, and
`[true] == [1]` is `false` — the interpreter does not leak Python's
bool-is-an-int accident. Arithmetic with a true/false value (`true + 1`,
`abs(true)`, `sum([true])`) is an error, and so is ordering one
(`true < 2`, `true > false`): booleans have no ordering. `AND`, `OR`,
`NOT` and conditions need true/false values, not numbers. Whole and
decimal numbers still compare by value: `1 == 1.0`, `[1, 2] == [1.0, 2.0]`
and `1.0 in [1, 2]` are all `true`, and class instances compare by
identity at any nesting depth (`[[a]] == [[a]]`, never `[[a]] == [[b]]`
for a different instance `b` with the same fields).

**Newcomer:** What is `RANGE 1 TO 3` when I keep it in a variable?

**Builder:** An ordinary list, `[1, 2, 3]`. It compares equal to that
list, you can append to it, alias it and mutate it like any list, and
`xs: array[int] = RANGE 5 TO 7` works. The honest cost: keeping a range
materializes it, so `xs = RANGE 1 TO 100000000` builds a hundred-million
element list. A counted loop is different — `for i in RANGE 1 TO
3000000` stays lazy and builds nothing. Dynamic bounds and steps at the
64-bit extremes behave the same everywhere: `RANGE 0 TO lo STEP lo` with
`lo` the smallest whole number is `[0, lo]`, with no overflow in the
step arithmetic.

**Newcomer:** `2 ** n` where `n` turns out negative?

**Builder:** `0.5` when `n` is -1, on every target, whether the exponent is
written directly or only appears while running. A power with no real-number
answer, like a negative base to a fractional exponent, is an error.

**Newcomer:** And when `n` is positive but large — `3 ** 34`?

**Builder:** Exact: `16677181699666569`, on every target that can hold it.
Whole-number powers are whole-number arithmetic, never a decimal
approximation, so `2 ** 63` is an overflow error everywhere instead of
printing `9.223372e18`. Internally the result of `int ** int` is a
**number** — whole or decimal, decided while running — and the typed
targets carry it as a tagged value so neither case loses precision. You
can write that type yourself: `n: number` holds either. (JavaScript and
TypeScript stop at ±(2^53 − 1) as before, loudly.) A `number` remembers
which of the two it currently is, on every target — JavaScript carries it
as a tagged value on `number`-typed paths only — so a decimal `number`,
even `3.0`, is refused wherever `int` is declared.

**Newcomer:** I wrote `x: int` and then put `1.5` in it.

**Builder:** That is an error, on the interpreter and every target. A
written annotation is a contract, not a hint and not a conversion:
`int` rejects `1.5` and `1.0` alike, `string` rejects numbers, `bool`
rejects `1`, `array[int]` rejects a decimal element, and the same check
runs at assignment, at a function call, at `RETURN`, and when appending.
The one widening is a whole number where `float` (or `number`) is
declared. `check --strict` catches the cases it can prove from the text;
the rest are caught while running. A function declared to return `int`
that ends without `RETURN` is an error too.

**Newcomer:** `xs[1.5]`? `for i in 1.5 to 3`? `MEM_GET(buf, 1.5)`?

**Builder:** Errors, everywhere. Positions, range bounds and steps, and
MEM sizes, positions and values are whole numbers. A decimal there is
never truncated and never `undefined` — including an integral decimal
like `xs[1.0]`, because a decimal is not a whole number even when it
happens to land on one.

**Newcomer:** `ys = xs`, then I change `ys`. Does `xs` change?

**Builder:** Yes — aliases stay aliases, like Python. But the element
contract belongs to the list object: if `xs` was declared `array[int]`,
appending `3.5` through `ys`, a parameter, a class field or a nested
list is an error everywhere, never a silent detachment. Converting to a
wider element type is the opposite: `ys: array[float] = xs` copies, so
changing `ys` never reaches back into `xs`.

**Newcomer:** Adding two lists?

**Builder:** `[1, 2] + [3]` is `[1, 2, 3]`, a new list; the originals are
unchanged. Adding a list to a non-list is an error, caught while checking
where the types are known.

**Newcomer:** Changing a list while looping over it?

**Builder:** Loop bounds are worked out once, before the first iteration,
and for-each walks a snapshot. Appending inside the body does not extend
the loop on any target. Arguments are likewise worked out left to right,
in the order you wrote them.

**Newcomer:** Pointers, dictionaries, imports?

**Builder:** Interpreter and Python only. Translating them elsewhere is refused with a message.

**Newcomer:** Memory?

**Builder:** Generated C links every allocation into an arena list through
an intrusive header — O(1) per allocation, no registry search — and frees
them all when the program exits, which is enough for LeakSanitizer to run
clean in CI. Growing a list copies into a fresh block and leaves the old
one registered until exit, so aliases stay valid; retained buffers sum to
a bounded multiple of the final size. It is still not a garbage
collector: a long-running program that allocates forever will grow. C++
uses RAII and shared pointers.

## 7. "When should I not use it?"

**Builder:** When you need libraries, files, networks, threads, or fine control of speed and memory. Unilingua has none of those yet. It is for learning, for working out an algorithm, and for carrying that algorithm into another language as a readable first draft.

## 8. "What is still unsettled?"

**Builder:** Honest list:

- standard input and files, which don't exist yet;
- real memory management in the C target beyond the exit-time arena;
- whether JavaScript/TypeScript should get full 64-bit integers via BigInt,
  or keep the loud refusal past 2^53.

**Newcomer:** You're telling me the flaws.

**Builder:** A language you can trust is one whose edges you've been shown.

---

*Further reading: [Why Unilingua](WHY_UNILINGUA.md) · [How Unilingua works](HOW_UNILINGUA_WORKS.md) · [Language reference](UNILINGUA_LANGUAGE.md) · [Research report status](RESEARCH_REPORT_STATUS.md)*
