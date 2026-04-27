import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from babel_interpreter import BabelInterpreter
from lang_rules.rules_factory import TargetLang


SAMPLE = """DEFINE fibonacci(n: int) -> int
    IF n <= 1
        RETURN n
    ELSE
        RETURN CALL fibonacci WITH n - 1 + CALL fibonacci WITH n - 2
    END IF
END FUNCTION

SET num TO 6
PRINT "Fibonacci of " + num + " is: " + CALL fibonacci WITH num
"""


BRANCHING = """SET secret TO 42
SET guess TO 42
IF guess = secret
    PRINT "hit"
ELSE IF guess > secret
    PRINT "high"
ELSE
    PRINT "low"
END IF
"""


CONTROL_FLOW = """DEFINE say_done() -> void
    PRINT "done"
END FUNCTION

SET total TO 0
FOR n IN RANGE 1 TO 5
    IF n = 2
        CONTINUE
    END IF
    IF n = 5
        BREAK
    END IF
    ADD n TO total
END FOR
SET ok TO TRUE
IF ok
    PRINT "total=" + total
END IF
CALL say_done
"""


LISTS = """SET numbers TO [1, 2, 3]
APPEND 4 TO numbers
SET numbers[1] TO 20
PRINT "Numbers: " + numbers
PRINT "Second: " + numbers[1]
PRINT "Length: " + LENGTH OF numbers
"""


class BabelCoreTests(unittest.TestCase):
    def test_interpreter_runs_recursive_functions_and_print_concat(self):
        output = BabelInterpreter().run(SAMPLE)
        self.assertEqual(output[-1], "Fibonacci of 6 is: 8")

    def test_parser_accepts_else_if_and_babel_equality(self):
        output = BabelInterpreter().run(BRANCHING)
        self.assertEqual(output, ["hit"])

    def test_range_break_continue_booleans_and_call_statement(self):
        output = BabelInterpreter().run(CONTROL_FLOW)
        self.assertEqual(output, ["total=8", "done"])

    def test_lists_indexing_append_and_length(self):
        output = BabelInterpreter().run(LISTS)
        self.assertEqual(output, ["Numbers: [1, 20, 3, 4]", "Second: 20", "Length: 4"])

    def test_check_reports_syntax_errors(self):
        diagnostics = BabelInterpreter().check("IF TRUE\n    PRINT \"missing end\"")
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("IF missing END IF", diagnostics[0])

    def test_compiled_targets_execute(self):
        expectations = {
            TargetLang.PYTHON: ([sys.executable], "output.py"),
            TargetLang.JAVASCRIPT: ([shutil.which("node")] if shutil.which("node") else None, "output.js"),
            TargetLang.TYPESCRIPT: None,
            TargetLang.JAVA: None,
            TargetLang.RUST: None,
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for target, command_info in expectations.items():
                if target == TargetLang.JAVA:
                    if not shutil.which("javac") or not shutil.which("java"):
                        self.skipTest("Java JDK not available")
                    source = tmp_path / "Output.java"
                    BabelInterpreter(target).compile(LISTS, str(source))
                    compile_result = subprocess.run(["javac", str(source)], capture_output=True, text=True)
                    self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
                    result = subprocess.run(["java", "Output"], cwd=tmp, capture_output=True, text=True)
                elif target == TargetLang.TYPESCRIPT:
                    if not shutil.which("tsc") or not shutil.which("node"):
                        self.skipTest("TypeScript toolchain not available")
                    source = tmp_path / "output.ts"
                    BabelInterpreter(target).compile(LISTS, str(source))
                    compile_result = subprocess.run(
                        ["cmd", "/c", "tsc", str(source), "--target", "ES2018", "--module", "commonjs"],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(compile_result.returncode, 0, compile_result.stderr or compile_result.stdout)
                    result = subprocess.run([shutil.which("node"), str(source.with_suffix(".js"))], capture_output=True, text=True)
                elif target == TargetLang.RUST:
                    if not shutil.which("rustc"):
                        self.skipTest("Rust toolchain not available")
                    source = tmp_path / "output.rs"
                    exe = tmp_path / "output.exe"
                    BabelInterpreter(target).compile(LISTS, str(source))
                    compile_result = subprocess.run(["rustc", str(source), "-o", str(exe)], capture_output=True, text=True)
                    self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
                    result = subprocess.run([str(exe)], capture_output=True, text=True)
                else:
                    command, filename = command_info
                    if command is None:
                        self.skipTest("Node.js not available")
                    source = tmp_path / filename
                    BabelInterpreter(target).compile(LISTS, str(source))
                    result = subprocess.run(command + [str(source)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Second: 20", result.stdout)
                self.assertIn("Length: 4", result.stdout)

    def test_new_target_generators_emit_expected_source(self):
        for target in (TargetLang.C, TargetLang.CPP, TargetLang.TYPESCRIPT, TargetLang.RUST):
            compiled = BabelInterpreter(target).compile(LISTS)
            self.assertIn("Length", compiled)
        self.assertIn("IntList", BabelInterpreter(TargetLang.C).compile(LISTS))
        self.assertIn("std::vector<int>", BabelInterpreter(TargetLang.CPP).compile(LISTS))
        self.assertIn("number[]", BabelInterpreter(TargetLang.TYPESCRIPT).compile(LISTS))
        self.assertIn("Vec", BabelInterpreter(TargetLang.RUST).compile(LISTS))


if __name__ == "__main__":
    unittest.main()
