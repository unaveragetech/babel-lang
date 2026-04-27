import subprocess
import sys
from lang_rules.rules_factory import RulesFactory, TargetLang

def run_test(lang):
    cmd = [sys.executable, "babel_interpreter.py", "test.bbl", lang]
    result = subprocess.run(cmd, capture_output=True, text=True)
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
