"""The `babel` command.

    babel --version
    babel run program.bbl            run it with the reference interpreter
    babel check program.bbl          look for mistakes (--strict for more)
    babel program.bbl js             translate to a target and run the result
    babel program.bbl rust           targets: python js ts java rust c cpp
    babel program.bbl c -o prog.c    write the generated program to prog.c
                                     (without -o it goes to a fresh temporary
                                     build directory; your folder is untouched)
    babel setup [--check] [rust|node|java|cc ...]
                                     fetch missing target toolchains, verified
    babel ide                        browser IDE (needs the `ide` extra)

The older form keeps working too: `python babel_interpreter.py program.bbl run`.
"""

from __future__ import annotations

import sys
from typing import Optional

from babel_version import __version__

HELP = __doc__.strip()

_TARGETS = ("python", "js", "ts", "java", "rust", "c", "cpp")


def main(argv: Optional[list[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        print(HELP, file=sys.stderr)
        return 2
    if args[0] in ("--help", "-h", "help"):
        print(HELP)
        return 0
    if args[0] in ("--version", "-V", "version"):
        print(f"babel {__version__}")
        return 0

    if args[0] == "setup":
        from babel_toolchain import main as setup_main

        return setup_main(args[1:])

    if args[0] == "ide":
        try:
            import flask  # noqa: F401
        except ImportError:
            print(
                "The browser IDE needs Flask. Install it with:\n"
                "  pip install \"babel-lang[ide] @ git+https://github.com/unaveragetech/babel-lang\"",
                file=sys.stderr,
            )
            return 1
        from start_ide import main as ide_main

        return ide_main(args[1:])

    if args[0] in ("run", "check"):
        if len(args) < 2:
            print(f"Usage: babel {args[0]} <input.bbl>" + (" [--strict]" if args[0] == "check" else ""), file=sys.stderr)
            return 2
        # babel run file.bbl  ->  interpreter form: file.bbl run
        args = [args[1], args[0], *args[2:]]

    from babel_interpreter import main as interpreter_main

    return interpreter_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
