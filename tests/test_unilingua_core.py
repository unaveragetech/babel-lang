import shutil
import subprocess  # nosec B404 - tests execute local toolchains intentionally
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from unilingua_interpreter import UnilinguaError, UnilinguaInterpreter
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


PY_IMPORTS = """IMPORT math
SET value TO math.sqrt(81)
PRINT "Sqrt: " + value
"""


POINTERS = """SET count TO 10
SET p TO ADDRESS OF count
SET DEREF p TO 42
PRINT "Count: " + count
PRINT "Deref: " + DEREF p
"""


CLASS_REUSE = """CLASS Counter
    DEFINE init(self, seed: int) -> void
        SET self.value TO seed
    END FUNCTION

    DEFINE inc(self, delta: int) -> int
        SET self.value TO self.value + delta
        RETURN self.value
    END FUNCTION

    DEFINE current(self) -> int
        RETURN self.value
    END FUNCTION
END CLASS

SET c TO NEW Counter WITH 10
PRINT "A:" + CALL c.inc WITH 5
PRINT "B:" + CALL c.current
"""


MEMORY_PRIMITIVES = """SET buf TO CALL MEM_NEW WITH 4
CALL MEM_SET WITH buf AND 0 AND 11
CALL MEM_SET WITH buf AND 1 AND 29
PRINT "L:" + CALL MEM_LEN WITH buf
PRINT "V:" + CALL MEM_GET WITH buf AND 1
"""


NO_RUNTIME_HELPERS = """SET n TO 1
IF n = 1
    SET n TO n + 1
END IF
"""


PY_USES_LEN_AND_MEM = """SET xs TO [1, 2, 3]
SET mem TO CALL MEM_NEW WITH 2
CALL MEM_SET WITH mem AND 1 AND 9
PRINT "len=" + LENGTH OF xs
"""


JS_TS_USES_RANGE_AND_MEM = """SET total TO 0
SET mem TO CALL MEM_NEW WITH 2
CALL MEM_SET WITH mem AND 0 AND 3
FOR i IN RANGE 1 TO 2
    ADD i TO total
END FOR
SET spread TO RANGE 1 TO 3
PRINT total
"""


FUNCTION_PRINT_ONLY = """DEFINE announce(message: string) -> void
    PRINT "Unilingua says: " + message
END FUNCTION

CALL announce WITH "write once, translate everywhere"
"""


class UnilinguaCoreTests(unittest.TestCase):
    def test_full_pipeline_script_transpiles_for_java_rust_c_cpp(self):
        fixture = ROOT_DIR / "tests" / "uni" / "test_full_multilang_pipeline.uni"
        code = fixture.read_text(encoding="utf-8")

        java_code = UnilinguaInterpreter(TargetLang.JAVA).compile(code)
        self.assertIn("static long _unilingua_double(long n)", java_code)
        self.assertIn("static long sum_array(ArrayList<Long> xs)", java_code)
        self.assertIn("new Counter(10L)", java_code)
        self.assertNotIn("static int double(int n)", java_code)

        rust_code = UnilinguaInterpreter(TargetLang.RUST).compile(code)
        self.assertIn("fn double(mut n: i64) -> i64", rust_code)
        self.assertIn("fn sum_array(mut xs: Rc<RefCell<Vec<i64>>>) -> i64", rust_code)
        self.assertIn("c = Counter::new(10);", rust_code)
        self.assertIn('"buf[0]="', rust_code)

        c_code = UnilinguaInterpreter(TargetLang.C).compile(code)
        self.assertIn("long long _unilingua_double(long long n)", c_code)
        self.assertIn("long long sum_array(List_int* xs)", c_code)
        self.assertIn("c = Counter_new(10LL);", c_code)
        self.assertNotIn("RANGE 0 TO", c_code)

        cpp_code = UnilinguaInterpreter(TargetLang.CPP).compile(code)
        self.assertIn("long long _unilingua_double(long long n)", cpp_code)
        self.assertIn("long long sum_array(std::shared_ptr<std::vector<long long>> xs)", cpp_code)
        self.assertIn("c = std::make_shared<Counter>(10LL);", cpp_code)
        self.assertNotIn("RANGE 0 TO", cpp_code)

    def test_interpreter_runs_recursive_functions_and_print_concat(self):
        output = UnilinguaInterpreter().run(SAMPLE)
        self.assertEqual(output[-1], "Fibonacci of 6 is: 8")

    def test_parser_accepts_else_if_and_unilingua_equality(self):
        output = UnilinguaInterpreter().run(BRANCHING)
        self.assertEqual(output, ["hit"])

    def test_range_break_continue_booleans_and_call_statement(self):
        output = UnilinguaInterpreter().run(CONTROL_FLOW)
        self.assertEqual(output, ["total=8", "done"])

    def test_lists_indexing_append_and_length(self):
        output = UnilinguaInterpreter().run(LISTS)
        self.assertEqual(output, ["Numbers: [1, 20, 3, 4]", "Second: 20", "Length: 4"])

    def test_check_reports_syntax_errors(self):
        diagnostics = UnilinguaInterpreter().check("IF TRUE\nPRINT \"missing end\"")
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("IF missing END IF", diagnostics[0])

    def test_python_stdlib_imports_work_in_runtime(self):
        output = UnilinguaInterpreter().run(PY_IMPORTS)
        self.assertEqual(output, ["Sqrt: 9"])

    def test_pointer_address_and_deref_runtime(self):
        output = UnilinguaInterpreter().run(POINTERS)
        self.assertEqual(output, ["Count: 42", "Deref: 42"])

    def test_class_methods_and_reusable_object_state(self):
        output = UnilinguaInterpreter().run(CLASS_REUSE)
        self.assertEqual(output, ["A:15", "B:15"])

    def test_memory_primitives_runtime(self):
        output = UnilinguaInterpreter().run(MEMORY_PRIMITIVES)
        self.assertEqual(output, ["L:4", "V:29"])

    def test_python_only_features_blocked_for_non_python_targets(self):
        with self.assertRaises(Exception) as ctx:
            UnilinguaInterpreter(TargetLang.JAVASCRIPT).compile(PY_IMPORTS)
        self.assertIn("Python-runtime-only features", str(ctx.exception))

    def test_check_reports_unknown_function(self):
        diagnostics = UnilinguaInterpreter().check('CALL missing_fn WITH 1')
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("unknown function `missing_fn`", diagnostics[0])

    def test_check_reports_wrong_function_arity_inside_expression(self):
        code = """DEFINE add(a: int, b: int) -> int
    RETURN a + b
END FUNCTION

SET x TO CALL add WITH 1
"""
        diagnostics = UnilinguaInterpreter().check(code)
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("expects 2 argument(s), got 1", diagnostics[0])

    def test_runtime_can_import_unilingua_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            module_path = Path(tmp) / "math_mod.uni"
            module_path.write_text(
                """SET module_value TO 7
DEFINE times2(x: int) -> int
    RETURN x * 2
END FUNCTION
""",
                encoding="utf-8",
            )
            main_code = f"""IMPORT UNILINGUA \"{module_path.as_posix()}\" AS m
PRINT \"V:\" + m.module_value
PRINT \"F:\" + m.times2(5)
"""
            output = UnilinguaInterpreter().run(main_code)
            self.assertEqual(output, ["V:7", "F:10"])

    def test_compile_rejects_import_unilingua_even_for_python_target(self):
        code = 'IMPORT UNILINGUA "./example_mod.uni" AS m\nPRINT m'
        with self.assertRaises(Exception) as ctx:
            UnilinguaInterpreter(TargetLang.PYTHON).compile(code)
        self.assertIn("runtime-only", str(ctx.exception))

    def test_strict_check_reports_undefined_variable(self):
        code = 'PRINT missing_name'
        diagnostics = UnilinguaInterpreter().check(code, strict=True)
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("undefined variable `missing_name`", diagnostics[0])

    def test_strict_check_reports_unreachable_statement(self):
        code = """DEFINE f() -> int
    RETURN 1
    PRINT "never"
END FUNCTION
"""
        diagnostics = UnilinguaInterpreter().check(code, strict=True)
        self.assertEqual(len(diagnostics), 1)
        self.assertIn("unreachable statement", diagnostics[0])

    def test_non_strict_check_does_not_emit_strict_diagnostics(self):
        code = 'PRINT missing_name'
        diagnostics = UnilinguaInterpreter().check(code)
        self.assertEqual(diagnostics, [])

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
                    javac_bin = shutil.which("javac")
                    java_bin = shutil.which("java")
                    if not javac_bin or not java_bin:
                        self.skipTest("Java JDK not available")
                    source = tmp_path / "Output.java"
                    UnilinguaInterpreter(target).compile(LISTS, str(source))
                    compile_result = subprocess.run(  # nosec B603 - trusted toolchain in test environment
                        [javac_bin, str(source)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
                    result = subprocess.run(  # nosec B603 - trusted toolchain in test environment
                        [java_bin, "Output"],
                        cwd=tmp,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                elif target == TargetLang.TYPESCRIPT:
                    tsc_bin = shutil.which("tsc")
                    node_bin = shutil.which("node")
                    if not tsc_bin or not node_bin:
                        self.skipTest("TypeScript toolchain not available")
                    source = tmp_path / "output.ts"
                    UnilinguaInterpreter(target).compile(LISTS, str(source))
                    compile_result = subprocess.run(  # nosec B603 - trusted toolchain in test environment
                        [tsc_bin, str(source), "--target", "ES2018", "--module", "commonjs"],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(compile_result.returncode, 0, compile_result.stderr or compile_result.stdout)
                    result = subprocess.run(  # nosec B603 - trusted toolchain in test environment
                        [node_bin, str(source.with_suffix(".js"))],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                elif target == TargetLang.RUST:
                    rustc_bin = shutil.which("rustc")
                    if not rustc_bin:
                        self.skipTest("Rust toolchain not available")
                    source = tmp_path / "output.rs"
                    exe = tmp_path / "output.exe"
                    UnilinguaInterpreter(target).compile(LISTS, str(source))
                    compile_result = subprocess.run(  # nosec B603 - trusted toolchain in test environment
                        [rustc_bin, str(source), "-o", str(exe)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
                    result = subprocess.run(  # nosec B603 - trusted generated executable in isolated temp directory
                        [str(exe)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                else:
                    command, filename = command_info
                    if command is None:
                        self.skipTest("Node.js not available")
                    source = tmp_path / filename
                    UnilinguaInterpreter(target).compile(LISTS, str(source))
                    result = subprocess.run(  # nosec B603 - trusted interpreter/tool binary from test harness
                        command + [str(source)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Second: 20", result.stdout)
                self.assertIn("Length: 4", result.stdout)

    def test_new_target_generators_emit_expected_source(self):
        for target in (TargetLang.C, TargetLang.CPP, TargetLang.TYPESCRIPT, TargetLang.RUST):
            compiled = UnilinguaInterpreter(target).compile(LISTS)
            self.assertIn("Length", compiled)
        self.assertIn("List_int", UnilinguaInterpreter(TargetLang.C).compile(LISTS))
        self.assertIn("std::vector<long long>", UnilinguaInterpreter(TargetLang.CPP).compile(LISTS))
        self.assertIn("number[]", UnilinguaInterpreter(TargetLang.TYPESCRIPT).compile(LISTS))
        self.assertIn("Vec", UnilinguaInterpreter(TargetLang.RUST).compile(LISTS))

    def test_class_features_compile_for_supported_targets(self):
        for target in (TargetLang.PYTHON, TargetLang.JAVASCRIPT, TargetLang.TYPESCRIPT, TargetLang.JAVA, TargetLang.CPP, TargetLang.C, TargetLang.RUST):
            compiled = UnilinguaInterpreter(target).compile(CLASS_REUSE)
            self.assertIn("Counter", compiled)

    def test_python_generator_omits_unused_helpers_by_default(self):
        compiled = UnilinguaInterpreter(TargetLang.PYTHON).compile(NO_RUNTIME_HELPERS)
        self.assertNotIn("def _unilingua_join", compiled)
        self.assertNotIn("def _unilingua_concat", compiled)
        self.assertNotIn("def _unilingua_len", compiled)
        self.assertNotIn("class _UnilinguaPointer", compiled)
        self.assertNotIn("def MEM_NEW", compiled)

    def test_python_generator_includes_only_used_helpers(self):
        compiled = UnilinguaInterpreter(TargetLang.PYTHON).compile(PY_USES_LEN_AND_MEM)
        self.assertIn("def _unilingua_join", compiled)
        self.assertIn("def _unilingua_len", compiled)
        self.assertIn("def MEM_NEW", compiled)
        self.assertIn("def MEM_SET", compiled)
        self.assertNotIn("class _UnilinguaPointer", compiled)

    def test_python_generator_can_force_full_helper_prelude(self):
        compiled = UnilinguaInterpreter(TargetLang.PYTHON, emit_all_helpers=True).compile(NO_RUNTIME_HELPERS)
        self.assertIn("def _unilingua_join", compiled)
        self.assertIn("def _unilingua_concat", compiled)
        self.assertIn("def _unilingua_len", compiled)
        self.assertIn("class _UnilinguaPointer", compiled)
        self.assertIn("def MEM_NEW", compiled)

    def test_js_generator_omits_unused_helpers_by_default(self):
        compiled = UnilinguaInterpreter(TargetLang.JAVASCRIPT).compile(NO_RUNTIME_HELPERS)
        self.assertNotIn("function _unilingua_range", compiled)
        self.assertNotIn("function MEM_NEW", compiled)

    def test_js_generator_includes_used_range_and_mem_helpers(self):
        compiled = UnilinguaInterpreter(TargetLang.JAVASCRIPT).compile(JS_TS_USES_RANGE_AND_MEM)
        self.assertIn("function _unilingua_range", compiled)
        self.assertIn("function MEM_NEW", compiled)
        self.assertIn("function MEM_SET", compiled)

    def test_ts_generator_omits_unused_helpers_by_default(self):
        compiled = UnilinguaInterpreter(TargetLang.TYPESCRIPT).compile(NO_RUNTIME_HELPERS)
        self.assertNotIn("function _unilingua_range", compiled)
        self.assertNotIn("function MEM_NEW", compiled)

    def test_ts_generator_includes_used_range_and_mem_helpers(self):
        compiled = UnilinguaInterpreter(TargetLang.TYPESCRIPT).compile(JS_TS_USES_RANGE_AND_MEM)
        self.assertIn("function _unilingua_range", compiled)
        self.assertIn("function MEM_NEW", compiled)
        self.assertIn("function MEM_SET", compiled)

    def test_python_generator_detects_print_helper_inside_function_body(self):
        compiled = UnilinguaInterpreter(TargetLang.PYTHON).compile(FUNCTION_PRINT_ONLY)
        self.assertIn("def _unilingua_join", compiled)
        self.assertNotIn("def _unilingua_concat", compiled)

        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "output.py"
            source.write_text(compiled, encoding="utf-8")
            result = subprocess.run(  # nosec B603 - trusted local python execution for test harness
                [sys.executable, str(source)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Unilingua says: write once, translate everywhere", result.stdout)

    def test_python_compiled_class_init_maps_to_dunder_init(self):
        compiled = UnilinguaInterpreter(TargetLang.PYTHON).compile(CLASS_REUSE)
        self.assertIn("def __init__(self, seed)", compiled)

        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "output.py"
            source.write_text(compiled, encoding="utf-8")
            result = subprocess.run(  # nosec B603 - trusted local python execution for test harness
                [sys.executable, str(source)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("A:15", result.stdout)
            self.assertIn("B:15", result.stdout)


class FriendlySyntaxTests(unittest.TestCase):
    def run_code(self, code):
        return UnilinguaInterpreter().run(code)

    def test_indentation_closes_blocks(self):
        out = self.run_code("function f(n: int) -> int\n    if n > 1\n        return 1\n    return 0\nprint f(5)\nprint f(0)")
        self.assertEqual(out, ["1", "0"])

    def test_plain_assignment_and_compound(self):
        out = self.run_code("x = 2\nx += 3\nx *= 2\nprint x")
        self.assertEqual(out, ["10"])

    def test_for_each_range_and_repeat(self):
        out = self.run_code("t = 0\nfor i in 1 to 3\n    t += i\nrepeat 2 times\n    t += 10\nprint t")
        self.assertEqual(out, ["26"])

    def test_bare_call_statement(self):
        out = self.run_code("function hi(a: string, b: string)\n    print a + b\nhi(\"x\", \"y\")")
        self.assertEqual(out, ["xy"])

    def test_functions_can_read_globals(self):
        out = self.run_code("g = 10\nfunction f(x: int) -> int\n    return x + g\nprint f(1)")
        self.assertEqual(out, ["11"])

    def test_error_names_the_line_and_variable(self):
        with self.assertRaises(UnilinguaError) as ctx:
            self.run_code("x = 1\nprint nope")
        self.assertIn("Line 2", str(ctx.exception))
        self.assertIn("nope", str(ctx.exception))

    def test_division_is_decimal(self):
        self.assertEqual(self.run_code("print 7 / 2\nprint 10 / 4 + 1"), ["3.5", "3.5"])

    def test_bare_return_and_numeric_print(self):
        out = self.run_code("function f(n: int)\n    if n > 1\n        return\n    print \"small\"\nf(5)\nf(0)\nprint 1 + 2\nprint \"n=\" + 1 + 2")
        self.assertEqual(out, ["small", "3", "n=12"])

    def test_function_can_append_to_global_list(self):
        out = self.run_code("xs = []\nfunction add(v: int)\n    append v to xs\nadd(4)\nprint xs")
        self.assertEqual(out, ["[4]"])

    def test_strict_warns_on_global_write(self):
        diags = UnilinguaInterpreter().check("t = 0\nfunction bump()\n    t = t + 1\nbump()", strict=True)
        self.assertTrue(any("global" in d for d in diags))


if __name__ == "__main__":
    unittest.main()
