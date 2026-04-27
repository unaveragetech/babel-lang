import os
import subprocess
import sys
import tempfile
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS


STATIC_DIR = Path(__file__).resolve().parent
PROJECT_DIR = STATIC_DIR.parent
INTERPRETER = PROJECT_DIR / "babel_interpreter.py"

app = Flask(__name__, static_folder=str(STATIC_DIR))
CORS(app)


def output_name(lang: str) -> str:
    return {
        "python": "output.py",
        "java": "Output.java",
        "js": "output.js",
        "ts": "output.ts",
        "rust": "output.rs",
        "c": "output.c",
        "cpp": "output.cpp",
    }.get(lang, f"output.{lang}")


@app.route("/run_interpreter", methods=["POST"])
def run_interpreter():
    data = request.get_json(force=True)
    bbl_text = data.get("bblText", "")
    lang = data.get("lang", "python")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        source = tmp_path / "program.bbl"
        source.write_text(bbl_text, encoding="utf-8")

        check_result = subprocess.run(
            [sys.executable, str(INTERPRETER), str(source), "check"],
            cwd=tmp,
            capture_output=True,
            text=True,
            timeout=20,
        )

        compile_result = subprocess.run(
            [sys.executable, str(INTERPRETER), str(source), lang],
            cwd=tmp,
            capture_output=True,
            text=True,
            timeout=20,
        )

        generated = tmp_path / output_name(lang)
        compiled_code = generated.read_text(encoding="utf-8").splitlines() if generated.exists() else []
        execution_output = []
        if compile_result.stdout.strip():
            execution_output.extend(compile_result.stdout.strip().splitlines())
        if compile_result.stderr.strip():
            execution_output.extend(compile_result.stderr.strip().splitlines())

        status = "ok" if compile_result.returncode == 0 else "error"
        return jsonify(
            {
                "status": status,
                "diagnostics": check_result.stderr.strip().splitlines(),
                "compiledCode": "\n".join(compiled_code),
                "executionOutput": "\n".join(execution_output),
                "outputLines": compiled_code + ["--- Execution Output ---"] + execution_output,
            }
        )


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/<path:path>")
def serve_static(path):
    return send_from_directory(STATIC_DIR, path)


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "5000")), debug=True)
