# Why Unilingua

## The real question

Every language answers a question. C asks *how close to the machine can we get?* Python asks *how readable can code be?* Rust asks *how do we make mistakes impossible?*

Unilingua asks something simpler and a bit odd:

> **What if the first thing a beginner (or a busy expert) writes was the idea itself, and everything else was handled for them?**

When people learn to program, most of their early struggle isn't thinking. It's *ceremony*: where the semicolon goes, why the brace is there, why `10 / 4` gave `2`, why text and numbers won't mix. None of that is the idea. It is the tax paid to the machine.

Unilingua tries to cut that tax to near zero without hiding what's actually going on.

## Three beliefs

### 1. Code should read like what you mean

`for each name in names` needs no explanation. Neither does `repeat 3 times` or `if score >= 90`. Unilingua keeps the vocabulary of ordinary instructions, and lets you use the short form (`total += i`) or the spelled-out one (`SET total TO total + i`) depending on mood.

Short does not mean cryptic. Unilingua avoids clever symbols. If a line needs a comment to explain what it does, the line is wrong, not the comment.

### 2. A detail you didn't choose shouldn't bite you

Languages are full of quiet traps: integer division that throws away the decimals, remainders that go negative, a list that gets secretly copied when you pass it, a number printed as `3.0` in one place and `3` in another.

Unilingua picks the answer a person would expect, writes it down, and makes it the same everywhere:

- division is always real division;
- `+` joins text if either side is text;
- lists and objects are shared, not copied;
- the printed form of every value is fixed.

When a rule is surprising, that is treated as a bug in Unilingua, not a lesson for you.

### 3. Your idea shouldn't be trapped in one language

Real work lives in many languages. A script becomes a web page, then a fast tool, then something embedded. Rewriting each time is where good ideas go to die.

So Unilingua is built to *carry an idea across*. You write it once, in words. Unilingua can hand it to Python, JavaScript, TypeScript, Java, Rust, C or C++, and the result does the same thing.

## What Unilingua is not

- **Not a "no-code" tool.** It's real code with real variables, loops and objects. It just doesn't make you jump through hoops.
- **Not for everything.** If you need to squeeze every last cycle out of a machine or build an operating system, use the languages Unilingua can turn into.
- **Not magic.** Where a feature doesn't map cleanly to a target, Unilingua says so clearly rather than guessing.

## A small test of the philosophy

Take this program:

```unilingua
price = 12
count = 4
print "Total: " + price * count
print price / count
```

A beginner reading it would say: it prints `Total: 48` and then `3`. In Unilingua it does, in every language it can become. In many languages the second line would give `3` for one set of numbers and `3.5` for others depending on hidden type rules, or quietly give `3.0`. That kind of difference is exactly what Unilingua is trying to take off your plate.
