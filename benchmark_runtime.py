from __future__ import annotations

import time

from unilingua_interpreter import UnilinguaInterpreter


BENCH_CODE = """DEFINE fib(n: int) -> int
    IF n <= 1
        RETURN n
    END IF
    RETURN CALL fib WITH n - 1 + CALL fib WITH n - 2
END FUNCTION

SET total TO 0
FOR i IN RANGE 1 TO 12
    ADD CALL fib WITH i TO total
END FOR
PRINT "total=" + total
"""


def run_benchmark(iterations: int = 50) -> None:
    interpreter = UnilinguaInterpreter()
    start = time.perf_counter()
    for _ in range(iterations):
        output = interpreter.run(BENCH_CODE)
        if not output or not output[-1].startswith("total="):
            raise RuntimeError("Benchmark validation failed")
    elapsed = time.perf_counter() - start
    per_run_ms = (elapsed / iterations) * 1000
    print(f"iterations={iterations}")
    print(f"total_seconds={elapsed:.4f}")
    print(f"avg_ms_per_run={per_run_ms:.2f}")


if __name__ == "__main__":
    run_benchmark()
