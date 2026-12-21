import subprocess  # nosec B404 - test harness executes local interpreter process
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from lang_rules.rules_factory import RulesFactory, TargetLang

TEST_DIR = Path(__file__).resolve().parent

def run_test(lang):
    cmd = [sys.executable, str(ROOT_DIR / "unilingua_interpreter.py"), str(TEST_DIR / "uni" / "test.uni"), lang]
    result = subprocess.run(  # nosec B603 - trusted local command vector for test execution
        cmd,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout + "\n" + result.stderr

def main():
    results = []
    for lang in RulesFactory._rules_map.keys():
        lang_name = lang.value
        results.append(f"=== Testing {lang_name} ===")
        output = run_test(lang_name)
        results.append(output)
        results.append("\n")
    with open("test_results.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(results))
    print("Test suite complete. Results written to test_results.txt.")

if __name__ == "__main__":
    main()
