# Changelog

## 0.6.0

- **Renamed: Babel Lang is now Unilingua.** The old name collided with the
  well-known JavaScript Babel transpiler, which made the project
  effectively invisible in search. Unilingua — one language, written once,
  meaning the same thing on every target — scales to more targets without
  a count in the name. The Python package and CLI are now `unilingua`
  (the `babel` command remains as a deprecated alias for this version),
  program files use the `.uni` extension (`.bbl` files still run), and
  `UNILINGUA_*` environment variables replace `BABEL_*` (the old names
  are still honoured as a fallback). `IMPORT UNILINGUA` replaces
  `IMPORT BABEL`, which is still accepted.
- Booleans are a distinct type from numbers on every target:
  `true == 1` is `false`, `1 in [true]` is `false`, bool arithmetic and
  ordering are errors, and conditions need true/false values.
- `RANGE` as a value materializes an ordinary list
  (`RANGE 1 TO 3 == [1, 2, 3]`); counted loops over `RANGE` stay lazy.
  Dynamic range bounds/steps at 64-bit extremes are exact and
  sanitizer-clean on C/C++.
- Cross-numeric equality and membership (`array[int]` vs `array[float]`
  vs `array[number]`, nested included) compare by value on every target.
- C++ `array[bool]` membership/equality and Rust nested class-instance
  equality/membership (`[[a]] == [[a]]`, identity semantics) compile and
  agree with the reference.
