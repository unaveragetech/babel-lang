"""The `babel` command and the legacy interpreter form agree."""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

import babel_cli
from babel_version import __version__


def _write(tmp_path, code='print "hi"'):
    prog = tmp_path / "prog.bbl"
    prog.write_text(code + "\n", encoding="utf-8")
    return str(prog)


def test_version_and_help(capsys):
    assert babel_cli.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == f"babel {__version__}"
    assert babel_cli.main(["--help"]) == 0
    assert "babel run" in capsys.readouterr().out
    assert babel_cli.main([]) == 2


def test_run_and_check(tmp_path, capsys):
    prog = _write(tmp_path)
    assert babel_cli.main(["run", prog]) == 0
    assert capsys.readouterr().out.strip() == "hi"
    assert babel_cli.main(["check", prog, "--strict"]) == 0
    assert "No syntax problems" in capsys.readouterr().out


def test_legacy_positional_form(tmp_path, capsys):
    prog = _write(tmp_path)
    assert babel_cli.main([prog, "run"]) == 0
    assert capsys.readouterr().out.strip() == "hi"
    assert babel_cli.main([prog, "check"]) == 0


def test_missing_file_is_an_error_not_a_traceback(tmp_path, capsys):
    assert babel_cli.main(["run", str(tmp_path / "nope.bbl")]) == 1
    assert "Error:" in capsys.readouterr().err


def test_version_single_source_of_truth():
    import babel_interpreter
    assert babel_interpreter.__version__ == __version__
    pyproject = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = { attr = "babel_version.__version__" }' in pyproject
    assert 'babel = "babel_cli:main"' in pyproject


def test_strict_check_knows_membership_operator():
    # Regression: `in` was reported as an undefined variable.
    from babel_interpreter import BabelInterpreter
    code = "xs = [1, 2]\nif 1 in xs\n    print \"y\"\n"
    assert BabelInterpreter().check(code, strict=True) == []
