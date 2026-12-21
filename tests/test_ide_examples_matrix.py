import shutil
import subprocess  # nosec B404 - integration test intentionally executes local toolchains
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

LANGS = ["python", "js", "ts", "java", "rust", "c", "cpp"]

IDE_EXAMPLES = {
    "hello": 'PRINT "Hello, World!"',
    "functions": '''DEFINE add_numbers(a: int, b: int) -> int
    RETURN a + b
END FUNCTION

SET total TO CALL add_numbers WITH 5 AND 3
PRINT "The sum is: " + total''',
    "fibonacci": '''DEFINE fibonacci(n: int) -> int
    IF n <= 1
        RETURN n
    ELSE
        RETURN CALL fibonacci WITH n - 1 + CALL fibonacci WITH n - 2
    END IF
END FUNCTION

SET num TO 8
PRINT "Fibonacci of " + num + " is: " + CALL fibonacci WITH num''',
    "range": '''SET total TO 0
FOR n IN RANGE 1 TO 5
    IF n = 2
        CONTINUE
    END IF
    IF n = 5
        BREAK
    END IF
    ADD n TO total
END FOR

PRINT "Total: " + total''',
    "lists": '''SET numbers TO [1, 2, 3]
APPEND 4 TO numbers
SET numbers[1] TO 20

PRINT "Numbers: " + numbers
PRINT "Second: " + numbers[1]
PRINT "Length: " + LENGTH OF numbers''',
    "branches": '''SET score TO 91

IF score >= 90
    PRINT "Grade: A"
ELSE IF score >= 80
    PRINT "Grade: B"
ELSE
    PRINT "Keep practicing"
END IF''',
    "standaloneCall": '''DEFINE announce(message: string) -> void
    PRINT "Unilingua says: " + message
END FUNCTION

CALL announce WITH "write once, translate everywhere"''',
    "classes": '''CLASS Counter
    DEFINE init(self, seed: int) -> void
        SET self.value TO seed
    END FUNCTION

    DEFINE inc(self, delta: int) -> int
        SET self.value TO self.value + delta
        RETURN self.value
    END FUNCTION
END CLASS

SET c TO NEW Counter WITH 10
PRINT "Counter=" + CALL c.inc WITH 5''',
    "memory": '''SET buf TO CALL MEM_NEW WITH 4
CALL MEM_SET WITH buf AND 0 AND 11
CALL MEM_SET WITH buf AND 1 AND 29

PRINT "len=" + CALL MEM_LEN WITH buf
PRINT "v1=" + CALL MEM_GET WITH buf AND 1''',
}


def _lang_available(lang: str) -> bool:
    if lang == "python":
        return True
    if lang == "js":
        return shutil.which("node") is not None
    if lang == "ts":
        return shutil.which("node") is not None and shutil.which("tsc") is not None
    if lang == "java":
        return shutil.which("javac") is not None and shutil.which("java") is not None
    if lang == "rust":
        return shutil.which("rustc") is not None
    if lang == "c":
        return shutil.which("gcc") is not None or shutil.which("clang") is not None
    if lang == "cpp":
        return shutil.which("g++") is not None or shutil.which("clang++") is not None
    return False


def _lang_runtime_healthy(lang: str) -> bool:
    if not _lang_available(lang):
        return False
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "smoke.uni"
        src.write_text('PRINT "smoke"', encoding="utf-8")
        result = subprocess.run(  # nosec B603 - trusted local command vector for test execution
            [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(src), lang],
            cwd=tmp,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return result.returncode == 0


def test_ide_examples_compile_and_run_for_available_targets():
    unavailable = [lang for lang in LANGS if not _lang_runtime_healthy(lang)]
    if len(unavailable) == len(LANGS):
        raise RuntimeError("No target toolchains available for IDE examples matrix test")

    failures: list[str] = []
    for lang in LANGS:
        if not _lang_runtime_healthy(lang):
            continue
        for name, code in IDE_EXAMPLES.items():
            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / "program.uni"
                src.write_text(code, encoding="utf-8")
                result = subprocess.run(  # nosec B603 - trusted local command vector for test execution
                    [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(src), lang],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    timeout=45,
                    check=False,
                )
                if result.returncode != 0:
                    excerpt = (result.stdout + "\n" + result.stderr).strip().splitlines()
                    msg = " | ".join(excerpt[:8])
                    failures.append(f"{lang}:{name}: {msg}")

    assert not failures, "\n".join(failures)
