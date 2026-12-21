#!/usr/bin/env python3
"""
Test script for Unilingua tutorial examples
Tests all examples for Python, Java, and JavaScript
"""

import os
import subprocess  # nosec B404 - test harness executes local interpreter process
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

examples = {
    'hello': 'PRINT "Hello, World!"',
    'calculator': '''DEFINE add_numbers(a, b) -> int
    SET result TO a + b
    RETURN result
END FUNCTION

SET x TO 5
SET y TO 3
SET total TO CALL add_numbers WITH x AND y
PRINT "The sum is: " + total''',
    'fibonacci': '''DEFINE fibonacci(n) -> int
    IF n <= 1
        RETURN n
    ELSE IF n = 2
        RETURN 1
    ELSE
        // Simple iterative approach for demo
        SET a TO 1
        SET b TO 1
        SET i TO 3
        WHILE i <= n
            SET temp TO a + b
            SET a TO b
            SET b TO temp
            SET i TO i + 1
        END WHILE
        RETURN b
    END IF
END FUNCTION

SET num TO 8
PRINT "Fibonacci of " + num + " is: " + CALL fibonacci WITH num''',
    'sorting': '''SET a TO 64
SET b TO 34
SET c TO 25
SET d TO 12
SET e TO 22

IF a > b
    SET temp TO a
    SET a TO b
    SET b TO temp
END IF
IF b > c
    SET temp TO b
    SET b TO c
    SET c TO temp
END IF
IF c > d
    SET temp TO c
    SET c TO d
    SET d TO temp
END IF
IF d > e
    SET temp TO d
    SET d TO e
    SET e TO temp
END IF

PRINT "Sorted numbers: " + a + ", " + b + ", " + c + ", " + d + ", " + e''',
    'guessing': '''SET secret TO 42
SET guess TO 42

PRINT "I'm thinking of a number between 1 and 100."
PRINT "You guessed: " + guess

IF guess = secret
    PRINT "Congratulations! You guessed it!"
ELSE
    PRINT "Wrong! The secret was " + secret
END IF''',
    'primes': '''SET test_num TO 7

// Simple prime check
IF test_num <= 1
    PRINT test_num + " is not prime"
ELSE IF test_num <= 3
    PRINT test_num + " is prime"
ELSE IF test_num % 2 = 0 OR test_num % 3 = 0
    PRINT test_num + " is not prime"
ELSE
    PRINT test_num + " is prime"
END IF''',
    'text': '''SET message TO "Hello Unilingua"
SET word_count TO 2  // Hello, Unilingua
PRINT "Message: " + message
PRINT "Word count: " + word_count
PRINT "This demonstrates string operations in Unilingua"'''
}

languages = ['python', 'java', 'js']

def run_example(name, code, lang):
    print(f"\n=== Testing {name} in {lang.upper()} ===")

    # Write code to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.uni', delete=False) as f:
        f.write(code)
        bbl_file = f.name

    try:
        # Run unilingua interpreter
        result = subprocess.run(  # nosec B603 - trusted local command vector for test execution
            [sys.executable, str(ROOT_DIR / 'unilingua_interpreter.py'), bbl_file, lang],
            capture_output=True, text=True, timeout=30, check=False
        )

        if result.returncode == 0:
            print("[PASS] Compilation and execution successful")
            # Check execution output - look for "Output:" line
            lines = result.stdout.strip().split('\n')
            output_found = False
            for line in lines:
                if line.strip() == "Output:":
                    output_found = True
                    continue
                if output_found and line.strip() and not line.startswith("Time:"):
                    print(f"Sample output: {line.strip()}")
                    break
            if not output_found:
                print("No execution output found")
        else:
            print(f"[FAIL] Return code: {result.returncode}")
            print(f"Error: {result.stderr.strip()}")

    except subprocess.TimeoutExpired:
        print("[TIMEOUT] Execution timed out")
    except Exception as e:
        print(f"[ERROR] Exception: {e}")
    finally:
        # Clean up
        try:
            os.unlink(bbl_file)
        except OSError:
            pass

import pytest


@pytest.mark.parametrize("name", sorted(examples))
def test_tutorial_example_runs(name):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".uni", delete=False) as f:
        f.write(examples[name])
        path = f.name
    try:
        result = subprocess.run(  # nosec B603 - trusted local command vector for test execution
            [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), path, "run"],
            capture_output=True, text=True, timeout=30, check=False,
        )
        assert result.returncode == 0, result.stderr
    finally:
        os.unlink(path)


def main():
    print("Unilingua Tutorial Examples Test Suite")
    print("===================================")

    for lang in languages:
        print(f"\n{'='*50}")
        print(f"Testing Language: {lang.upper()}")
        print(f"{'='*50}")

        for name, code in examples.items():
            run_example(name, code, lang)

    print(f"\n{'='*50}")
    print("Test Suite Complete")
    print(f"{'='*50}")

if __name__ == '__main__':
    main()