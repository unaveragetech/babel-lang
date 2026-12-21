"""The `unilingua` command.

    unilingua --version
    unilingua run program.uni            run it with the reference interpreter
    unilingua check program.uni          look for mistakes (--strict for more)
    unilingua program.uni js             translate to a target and run the result
    unilingua program.uni rust           targets: python js ts java rust c cpp
    unilingua program.uni c -o prog.c    write the generated program to prog.c
                                     (without -o it goes to a fresh temporary
                                     build directory; your folder is untouched)
    unilingua setup [--check] [rust|node|java|cc ...]
                                     fetch missing target toolchains, verified
    unilingua ide                        browser IDE (needs the `ide` extra)

The older form keeps working too: `python unilingua_interpreter.py program.uni run`.
"""

from __future__ import annotations

import sys
from typing import Optional

from unilingua_version import __version__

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
        print(f"unilingua {__version__}")
        return 0

    if args[0] == "setup":
        from unilingua_toolchain import main as setup_main

        return setup_main(args[1:])

    if args[0] == "ide":
        try:
            import flask  # noqa: F401
        except ImportError:
            print(
                "The browser IDE needs Flask. Install it with:\n"
                "  pip install \"unilingua[ide] @ git+https://github.com/unaveragetech/unilingua\"",
                file=sys.stderr,
            )
            return 1
        from start_ide import main as ide_main

        return ide_main(args[1:])

    if args[0] in ("run", "check"):
        if len(args) < 2:
            print(f"Usage: unilingua {args[0]} <input.uni>" + (" [--strict]" if args[0] == "check" else ""), file=sys.stderr)
            return 2
        # unilingua run file.uni  ->  interpreter form: file.uni run
        args = [args[1], args[0], *args[2:]]

    from unilingua_interpreter import main as interpreter_main

    return interpreter_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
