import os
import re
import subprocess  # nosec B404 - needed to invoke local interpreter process
import sys
import tempfile
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from datetime import datetime
import uuid
from time import perf_counter

from flask import Flask, jsonify, request, send_from_directory


STATIC_DIR = Path(__file__).resolve().parent
PROJECT_DIR = STATIC_DIR.parent
INTERPRETER = PROJECT_DIR / "unilingua_interpreter.py"
DOCS_DIR = PROJECT_DIR / "docs"
# Run artifacts live in the project when running from a checkout. From an
# installed wheel PROJECT_DIR is site-packages (often read-only), so fall
# back to ./artifacts under the current directory. UNILINGUA_IDE_ARTIFACTS wins.
IDE_RUN_OUTPUTS_DIR = Path(
    (os.environ.get("UNILINGUA_IDE_ARTIFACTS") or os.environ.get("BABEL_IDE_ARTIFACTS"))
    or (PROJECT_DIR / "artifacts" / "ide_runs" if (PROJECT_DIR / "docs").is_dir()
        else Path.cwd() / "artifacts" / "ide_runs")
)

app = Flask(__name__, static_folder=str(STATIC_DIR))

# This server executes Unilingua programs, so it must only ever answer its own
# page. The IDE frontend is served from this same origin and needs no CORS;
# wildcard CORS previously let any website the user visited POST programs to
# /run_interpreter and have them executed locally. Reject non-local Host
# headers (DNS rebinding) and anything but exact same-origin requests.
_LOCAL_HOSTNAMES = {"localhost", "127.0.0.1", "::1"}


@app.before_request
def _reject_cross_origin():
    hostname = urllib.parse.urlsplit(f"//{request.host}").hostname
    if hostname not in _LOCAL_HOSTNAMES:
        return jsonify({"status": "error", "message": "The Unilingua IDE only answers on localhost."}), 403
    origin = request.headers.get("Origin")
    if origin:
        # Exact same-origin: scheme, host and port must all match the
        # request itself. Another local server on a different port is a
        # different origin and is refused, like any other website.
        parsed = urllib.parse.urlsplit(origin)
        host = urllib.parse.urlsplit(f"//{request.host}")
        default_port = 443 if request.scheme == "https" else 80
        same = (
            parsed.scheme == request.scheme
            and parsed.hostname == hostname
            and (parsed.port or default_port) == (host.port or default_port)
        )
        if not same:
            return jsonify({"status": "error", "message": "Cross-origin requests to the Unilingua IDE are refused."}), 403
    return None


def _interpreter_env() -> dict:
    """Environment for interpreter subprocesses: IMPORT restricted to the
    interpreter's safe-module allowlist (see UNILINGUA_RESTRICT_IMPORTS)."""
    return {**os.environ, "UNILINGUA_RESTRICT_IMPORTS": "1"}

ALLOWED_LANGS = {"python", "java", "js", "ts", "rust", "c", "cpp"}

LANGUAGE_LABELS = {
    "python": "Python",
    "js": "JavaScript",
    "ts": "TypeScript",
    "java": "Java",
    "rust": "Rust",
    "c": "C",
    "cpp": "C++",
}

CONVERSION_HINTS = {
    "SET": {
        "python": "`SET x TO expr` → `x = expr`",
        "js": "`SET x TO expr` → `let x = expr`",
        "ts": "`SET x TO expr` → `let x: type = expr` (inferred/annotated)",
        "java": "`SET x TO expr` → typed local variable declaration/assignment",
        "rust": "`SET x TO expr` → `let mut x = expr`",
        "c": "`SET x TO expr` → typed C variable assignment",
        "cpp": "`SET x TO expr` → typed C++ variable assignment",
    },
    "DEFINE": {
        "python": "`DEFINE fn(...)` → `def fn(...):`",
        "js": "`DEFINE fn(...)` → `function fn(...) { ... }`",
        "ts": "`DEFINE fn(...)` → typed TypeScript function",
        "java": "`DEFINE fn(...)` → static Java method",
        "rust": "`DEFINE fn(...)` → Rust `fn`",
        "c": "`DEFINE fn(...)` → C function",
        "cpp": "`DEFINE fn(...)` → C++ function",
    },
    "IF": {
        "python": "Unilingua IF/ELSE IF/ELSE lowered to Python if/elif/else",
        "js": "Unilingua IF/ELSE IF/ELSE lowered to JS if/else if/else",
        "ts": "Unilingua IF/ELSE IF/ELSE lowered to TS if/else if/else",
        "java": "Unilingua IF/ELSE IF/ELSE lowered to Java if/else if/else",
        "rust": "Unilingua IF/ELSE IF/ELSE lowered to Rust if/else if/else",
        "c": "Unilingua IF/ELSE IF/ELSE lowered to C if/else if/else",
        "cpp": "Unilingua IF/ELSE IF/ELSE lowered to C++ if/else if/else",
    },
    "FOR": {
        "python": "`FOR ... IN RANGE` → Python `for` with generated range expression",
        "js": "`FOR ... IN RANGE` → JS loop over generated range helper",
        "ts": "`FOR ... IN RANGE` → TS loop over generated range helper",
        "java": "`FOR ... IN RANGE` → Java foreach over helper array",
        "rust": "`FOR ... IN RANGE` → Rust `for` over helper vector",
        "c": "`FOR ... IN RANGE` → C loop over generated IntList range",
        "cpp": "`FOR ... IN RANGE` → C++ range loop over vector",
    },
    "CLASS": {
        "python": "`CLASS` lowered to Python class",
        "js": "`CLASS` lowered to JavaScript class",
        "ts": "`CLASS` lowered to TypeScript class",
        "java": "`CLASS` lowered to nested/static Java class",
        "rust": "`CLASS` lowered to Rust struct + impl",
        "c": "`CLASS` lowered to C struct + generated methods",
        "cpp": "`CLASS` lowered to C++ class",
    },
    "MEM_NEW": {
        "python": "`MEM_*` mapped to Python helper functions",
        "js": "`MEM_*` mapped to JS helper functions",
        "ts": "`MEM_*` mapped to TS helper functions",
        "java": "`MEM_*` mapped to Java helper methods",
        "rust": "`MEM_*` mapped to Rust helper functions",
        "c": "`MEM_*` mapped to C IntList helper functions",
        "cpp": "`MEM_*` mapped to C++ vector helper functions",
    },
}

DOC_HINT_LINKS = {
    "types": "UNILINGUA_TYPE_SYSTEM.md",
    "language": "UNILINGUA_LANGUAGE.md",
    "guide": "UNILINGUA_USER_GUIDE.md",
    "matrix": "LANGUAGE_SUPPORT_MATRIX.md",
    "cheatsheet": "OLLAMA_UNILINGUA_CHEAT_SHEET.md",
}

DEFAULT_OLLAMA_BASE_URL = os.environ.get("UNILINGUA_OLLAMA_URL", "http://127.0.0.1:11434").strip()
DEFAULT_OLLAMA_CHAT_MODEL = os.environ.get("UNILINGUA_OLLAMA_CHAT_MODEL", "llama3.1").strip()
DEFAULT_OLLAMA_EMBED_MODEL = os.environ.get("UNILINGUA_OLLAMA_EMBED_MODEL", "nomic-embed-text").strip()
DEFAULT_OLLAMA_TIMEOUT_SECONDS = int(os.environ.get("UNILINGUA_OLLAMA_TIMEOUT_SECONDS", "120"))

_DOC_CACHE: dict[str, object] = {
    "stamp": None,
    "chunks": [],
}


def _normalize_model_name(name: str) -> str:
    model = (name or "").strip().strip('"').strip("'").strip()
    model = re.sub(r"\s+", "", model)
    return model


def _safe_timeout_seconds(raw_value: str | None, fallback: int = DEFAULT_OLLAMA_TIMEOUT_SECONDS) -> int:
    try:
        parsed = int((raw_value or "").strip())
    except (TypeError, ValueError, AttributeError):
        return fallback
    return max(5, parsed)


def _current_ollama_config() -> tuple[str, str, str, bool]:
    base_url = (os.environ.get("UNILINGUA_OLLAMA_URL") or DEFAULT_OLLAMA_BASE_URL or "http://127.0.0.1:11434").strip()
    raw_chat = os.environ.get("UNILINGUA_OLLAMA_CHAT_MODEL")
    chat_model = _normalize_model_name(raw_chat if raw_chat is not None else DEFAULT_OLLAMA_CHAT_MODEL)
    embed_model = _normalize_model_name(os.environ.get("UNILINGUA_OLLAMA_EMBED_MODEL") or DEFAULT_OLLAMA_EMBED_MODEL)
    chat_explicit = raw_chat is not None and raw_chat.strip() != ""
    if not chat_model:
        chat_model = "llama3.1"
    if not embed_model:
        embed_model = "nomic-embed-text"
    return base_url, chat_model, embed_model, chat_explicit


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


def output_extension(lang: str) -> str:
    return {
        "python": "py",
        "java": "java",
        "js": "js",
        "ts": "ts",
        "rust": "rs",
        "c": "c",
        "cpp": "cpp",
    }.get(lang, lang)


def _make_ide_run_artifact_paths(lang: str) -> dict[str, Path]:
    IDE_RUN_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    run_id = uuid.uuid4().hex[:8]
    base = f"unilingua_ide_{timestamp}_{lang}_{run_id}"
    ext = output_extension(lang)
    return {
        "source": IDE_RUN_OUTPUTS_DIR / f"{base}.uni",
        "compiled": IDE_RUN_OUTPUTS_DIR / f"{base}.{ext}",
        "runtime": IDE_RUN_OUTPUTS_DIR / f"{base}.runtime.log",
        "diagnostics": IDE_RUN_OUTPUTS_DIR / f"{base}.diagnostics.log",
        "metadata": IDE_RUN_OUTPUTS_DIR / f"{base}.json",
    }


def _as_project_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_DIR.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def _safe_doc_path(name: str) -> Path | None:
    candidate = (DOCS_DIR / name).resolve()
    try:
        candidate.relative_to(DOCS_DIR.resolve())
    except ValueError:
        return None
    if not candidate.exists() or not candidate.is_file() or candidate.suffix.lower() != ".md":
        return None
    return candidate


def _collect_used_constructs(bbl_text: str) -> list[str]:
    used: list[str] = []
    lines = bbl_text.splitlines()
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        upper = stripped.upper()
        if upper.startswith("SET ") and "SET" not in used:
            used.append("SET")
        if upper.startswith("DEFINE ") and "DEFINE" not in used:
            used.append("DEFINE")
        if upper.startswith("IF ") and "IF" not in used:
            used.append("IF")
        if upper.startswith("FOR ") and "FOR" not in used:
            used.append("FOR")
        if upper.startswith("CLASS ") and "CLASS" not in used:
            used.append("CLASS")
        if "MEM_NEW" in upper and "MEM_NEW" not in used:
            used.append("MEM_NEW")
    return used


def _build_sequence_text(
    bbl_text: str,
    lang: str,
    diagnostics: list[str],
    compile_status_ok: bool,
    compiled_code: list[str],
    execution_output: list[str],
) -> str:
    lang_label = LANGUAGE_LABELS.get(lang, lang)
    source_lines = [line for line in bbl_text.splitlines() if line.strip()]
    used_constructs = _collect_used_constructs(bbl_text)

    steps: list[str] = []
    steps.append("1) Source intake")
    steps.append(f"   - Received {len(source_lines)} non-empty Unilingua line(s).")

    steps.append("2) Parse + validation")
    if diagnostics:
        steps.append(f"   - Strict diagnostics reported {len(diagnostics)} issue(s).")
        for item in diagnostics:
            steps.append(f"     • {item}")
    else:
        steps.append("   - No strict diagnostics detected.")

    steps.append("3) Unilingua → target conversion")
    steps.append(f"   - Selected target: {lang_label}")
    if used_constructs:
        for construct in used_constructs:
            hint = CONVERSION_HINTS.get(construct, {}).get(lang)
            if hint:
                steps.append(f"   - {hint}")
    else:
        steps.append("   - No major constructs detected (likely a minimal script).")

    steps.append("4) Generated code")
    steps.append(f"   - Produced {len(compiled_code)} line(s) of {lang_label} output.")
    preview = compiled_code
    if preview:
        steps.append("   - Preview:")
        for line in preview:
            steps.append(f"       {line}")

    steps.append("5) Execute generated target")
    if compile_status_ok:
        steps.append("   - Target compile/run pipeline completed.")
    else:
        steps.append("   - Target compile/run pipeline reported errors.")

    if execution_output:
        steps.append("   - Runtime output summary:")
        for line in execution_output:
            steps.append(f"     • {line}")
    else:
        steps.append("   - No runtime output captured.")

    return "\n".join(steps)


def _request_json(url: str, payload: dict, timeout_seconds: int = 20) -> dict:
    body = json.dumps(payload).encode("utf-8")
    request_obj = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request_obj, timeout=timeout_seconds) as response:  # nosec B310 - fixed local Ollama URL by default
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            raw = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw)
            detail = str(parsed.get("error") or raw).strip()
        except (json.JSONDecodeError, OSError, ValueError):
            detail = str(exc)
        raise ValueError(f"HTTP {exc.code}: {detail}") from exc


def _request_get_json(url: str, timeout_seconds: int = 10) -> dict:
    request_obj = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(request_obj, timeout=timeout_seconds) as response:  # nosec B310 - fixed local Ollama URL by default
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ValueError(f"HTTP {exc.code}: could not GET {url}") from exc


def _list_ollama_models(base_url: str) -> list[str]:
    try:
        data = _request_get_json(f"{base_url.rstrip('/')}/api/tags", timeout_seconds=10)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError):
        return []

    models = data.get("models")
    if not isinstance(models, list):
        return []

    names: list[str] = []
    for item in models:
        if isinstance(item, dict):
            name = _normalize_model_name(str(item.get("name") or ""))
            if name:
                names.append(name)
    return names


def _resolve_chat_model(base_url: str, preferred_model: str, warn_on_fallback: bool = True) -> tuple[str, str | None]:
    preferred_model = _normalize_model_name(preferred_model)
    available = _list_ollama_models(base_url)
    if not available:
        return preferred_model, None

    if preferred_model in available:
        return preferred_model, None

    fallback_candidates = ["llama3.1", "qwen2.5", "phi3", "mistral"]
    for candidate in fallback_candidates:
        if candidate in available:
            warning = (
                f"Preferred model `{preferred_model}` not available; using installed model `{candidate}`."
                if warn_on_fallback
                else None
            )
            return (candidate, warning)

    chosen = available[0]
    warning = (
        f"Preferred model `{preferred_model}` not available; using installed model `{chosen}`."
        if warn_on_fallback
        else None
    )
    return (chosen, warning)


def _normalize_text_tokens(text: str) -> list[str]:
    return [tok for tok in re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*", text.lower()) if len(tok) >= 2]


def _chunk_markdown(name: str, content: str, chunk_size: int = 900) -> list[dict[str, str]]:
    chunks: list[dict[str, str]] = []
    current_header = "Overview"
    current_lines: list[str] = []
    current_len = 0

    def flush() -> None:
        nonlocal current_lines, current_len
        if not current_lines:
            return
        text = "\n".join(current_lines).strip()
        if text:
            chunks.append({"source": name, "section": current_header, "text": text})
        current_lines = []
        current_len = 0

    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        if line.startswith("#"):
            flush()
            current_header = line.lstrip("# ").strip() or "Overview"
            continue

        current_lines.append(line)
        current_len += len(line) + 1
        if current_len >= chunk_size:
            flush()

    flush()
    return chunks


def _docs_cache_stamp() -> tuple[tuple[str, int], ...]:
    stamp: list[tuple[str, int]] = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        try:
            mtime = int(path.stat().st_mtime)
        except OSError:
            mtime = 0
        stamp.append((path.name, mtime))
    return tuple(stamp)


def _get_docs_chunks() -> list[dict[str, str]]:
    stamp = _docs_cache_stamp()
    if _DOC_CACHE.get("stamp") == stamp and isinstance(_DOC_CACHE.get("chunks"), list):
        return _DOC_CACHE.get("chunks", [])  # type: ignore[return-value]

    chunks: list[dict[str, str]] = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        chunks.extend(_chunk_markdown(path.name, content))

    _DOC_CACHE["stamp"] = stamp
    _DOC_CACHE["chunks"] = chunks
    return chunks


def _score_chunks_lexical(question: str, chunks: list[dict[str, str]], top_k: int = 6) -> list[dict[str, str]]:
    q_tokens = _normalize_text_tokens(question)
    if not q_tokens:
        return chunks[:top_k]
    q_set = set(q_tokens)
    scored: list[tuple[float, dict[str, str]]] = []
    for chunk in chunks:
        c_tokens = _normalize_text_tokens(chunk["text"])
        if not c_tokens:
            continue
        overlap = len(q_set.intersection(c_tokens))
        density = overlap / max(1, int(math.sqrt(len(c_tokens))))
        if overlap > 0:
            scored.append((density, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:top_k]]


def _embed_text_ollama(base_url: str, model: str, text: str) -> list[float] | None:
    payload = {"model": model, "prompt": text}
    endpoints = ["/api/embeddings", "/api/embed"]
    for endpoint in endpoints:
        try:
            data = _request_json(f"{base_url.rstrip('/')}{endpoint}", payload, timeout_seconds=25)
            if isinstance(data.get("embedding"), list):
                return data["embedding"]
            if isinstance(data.get("embeddings"), list) and data["embeddings"]:
                first = data["embeddings"][0]
                if isinstance(first, list):
                    return first
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError):
            continue
    return None


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return -1.0
    dot = sum(x * y for x, y in zip(a, b))
    a_mag = math.sqrt(sum(x * x for x in a))
    b_mag = math.sqrt(sum(y * y for y in b))
    if a_mag == 0 or b_mag == 0:
        return -1.0
    return dot / (a_mag * b_mag)


def _retrieve_doc_context(question: str, code: str = "", top_k: int = 4) -> tuple[list[dict[str, str]], str]:
    chunks = _get_docs_chunks()
    if not chunks:
        return [], "none"

    retrieval_query = question
    code_upper = code.upper()
    code_hints: list[str] = []
    if "IF " in code_upper or "ELSE IF" in code_upper or "END IF" in code_upper:
        code_hints.append("conditions branching if else if else end if")
    if "FOR " in code_upper or "WHILE " in code_upper:
        code_hints.append("loops range for while")
    if "DEFINE " in code_upper:
        code_hints.append("function definition call")
    if code_hints:
        retrieval_query = f"{question}\n{code}\n{' '.join(code_hints)}"

    def alignment_boost(chunk: dict[str, str]) -> float:
        text = f"{chunk.get('section', '')}\n{chunk.get('text', '')}".lower()
        boost = 0.0
        has_if = "IF " in code_upper or "ELSE IF" in code_upper or "END IF" in code_upper
        has_loops = "FOR " in code_upper or "WHILE " in code_upper
        has_class = "CLASS " in code_upper
        has_mem = "MEM_" in code_upper

        if has_if and any(tok in text for tok in ["condition", "if", "else if", "end if", "comparison"]):
            boost += 0.35
        if has_loops and any(tok in text for tok in ["while", "for", "range", "loop"]):
            boost += 0.30
        if has_class and any(tok in text for tok in ["class", "new", "method", "self."]):
            boost += 0.30
        if has_mem and any(tok in text for tok in ["mem_new", "mem_get", "mem_set", "mem_len"]):
            boost += 0.30

        if has_if and not has_loops and any(tok in text for tok in ["while", "for loops"]):
            boost -= 0.20
        return boost

    lexical_candidates = _score_chunks_lexical(retrieval_query, chunks, top_k=10)
    if not lexical_candidates:
        lexical_candidates = chunks[:10]

    base_url, _, embed_model, _ = _current_ollama_config()
    q_vec = _embed_text_ollama(base_url, embed_model, retrieval_query)
    if q_vec is None:
        rescored = sorted(lexical_candidates, key=lambda c: alignment_boost(c), reverse=True)
        return rescored[:top_k], "lexical"

    ranked: list[tuple[float, dict[str, str]]] = []
    for chunk in lexical_candidates:
        c_vec = _embed_text_ollama(base_url, embed_model, chunk["text"][:1800])
        if c_vec is None:
            continue
        ranked.append((_cosine_similarity(q_vec, c_vec), chunk))

    if not ranked:
        rescored = sorted(lexical_candidates, key=lambda c: alignment_boost(c), reverse=True)
        return rescored[:top_k], "lexical"

    ranked.sort(key=lambda item: item[0] + alignment_boost(item[1]), reverse=True)
    return [item[1] for item in ranked[:top_k]], "ollama-embeddings"


def _derive_type_hints(bbl_text: str, diagnostics: list[str], lang: str) -> list[str]:
    hints: list[str] = []
    diag_text = "\n".join(diagnostics).lower()

    if diagnostics:
        hints.append("Start with the first diagnostic line number; later errors are often side effects.")

    if "unknown statement" in diag_text:
        hints.append(
            "Unknown statement likely means Unilingua keyword mismatch. Check keyword forms in "
            f"{DOC_HINT_LINKS['language']} (SET, DEFINE, IF, FOR, CLASS, CALL, MEM_*)."
        )
    if "undefined" in diag_text or "not defined" in diag_text:
        hints.append(
            "Undefined name/function: ensure declaration order and spelling. See scope + function notes in "
            f"{DOC_HINT_LINKS['guide']}."
        )
    if "type" in diag_text or "cannot" in diag_text and "string" in diag_text:
        hints.append(
            "Type mismatch detected: align declared param/return types and coercion rules using "
            f"{DOC_HINT_LINKS['types']}."
        )
    if "python-runtime-only" in diag_text or "runtime-only" in diag_text:
        hints.append(
            "This source uses Python-only runtime features. Either target `python` or refactor for portability; see "
            f"{DOC_HINT_LINKS['matrix']}."
        )

    upper = bbl_text.upper()
    if "MEM_" in upper and lang in {"c", "cpp", "rust", "java", "ts", "js", "python"}:
        hints.append(
            "For MEM_* workflows, keep indices in bounds and validate with MEM_LEN before MEM_GET/MEM_SET (see UNILINGUA_LANGUAGE.md)."
        )
    if "CLASS " in upper and "DEFINE INIT" not in upper:
        hints.append("Class tip: define an init method for predictable object state across targets.")

    if not hints:
        hints.append(
            "No immediate type/syntax red flags. For deeper guidance, ask a question in the AI Tutor tab (grounded by docs)."
        )
    return hints


def _call_ollama_chat(question: str, code: str, context_chunks: list[dict[str, str]]) -> tuple[str, str, str, str | None]:
    base_url, preferred_model, _, chat_explicit = _current_ollama_config()
    chosen_model, model_warning = _resolve_chat_model(base_url, preferred_model, warn_on_fallback=chat_explicit)
    context_text = "\n\n".join(
        [
            f"[{item['source']} :: {item['section']}]\n{item['text'][:1200]}"
            for item in context_chunks
        ]
    )
    prompt = (
        "You are Unilingua IDE Tutor. Answer using repository docs context first. "
        "Be practical and short. If uncertain, say so and reference likely docs.\n"
        "Rules:\n"
        "1) If code is provided and user asks to explain it, explain only constructs present in that code.\n"
        "2) Prefer line-by-line explanation for short snippets.\n"
        "3) Do not use LaTeX/math notation; use plain text comparisons like '91 >= 90 is true'.\n"
        "4) Do not mention unrelated features (e.g., loops) unless they are present.\n"
        "5) Keep terminology aligned with Unilingua keywords exactly as written (IF, ELSE IF, END IF, etc.).\n\n"
        f"Question:\n{question}\n\n"
        f"Current Unilingua code (may be empty):\n{code or '(none)'}\n\n"
        f"Docs context:\n{context_text}"
    )
    payload = {
        "model": chosen_model,
        "prompt": prompt,
        "stream": False,
    }
    ollama_timeout = _safe_timeout_seconds(os.environ.get("UNILINGUA_OLLAMA_TIMEOUT_SECONDS"))
    data = _request_json(f"{base_url.rstrip('/')}/api/generate", payload, timeout_seconds=ollama_timeout)
    response = str(data.get("response") or "").strip()
    return response, chosen_model, base_url, model_warning


def _extract_unilingua_code_from_text(text: str) -> str:
    if not text:
        return ""
    fenced = re.findall(r"```(?:unilingua)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        best = max(fenced, key=len).strip()
        return best

    lines = [ln.rstrip() for ln in text.splitlines()]
    codeish = [ln for ln in lines if re.search(r"\b(SET|DEFINE|IF|ELSE|END|RETURN|CALL|PRINT|CLASS|FOR|WHILE|APPEND|IMPORT|DEREF|ADDRESS|RANGE)\b", ln, flags=re.IGNORECASE)]
    return "\n".join(codeish).strip()


def _local_code_help(question: str, code: str) -> list[str]:
    tips: list[str] = []
    merged = f"{question}\n{code}".strip()
    upper = merged.upper()

    if "FIBONACCI" in upper:
        tips.append("For Fibonacci, the canonical base case is `IF n <= 1 RETURN n`.")
        if re.search(r"N\s*-\s*\d{3,}", upper):
            tips.append("Your recursive step subtracts huge constants; Fibonacci should recurse with `n - 1` and `n - 2`.")
        tips.append("Very large negative jumps produce incorrect values and make the logic no longer Fibonacci.")

    if "I DONT UNDERSTAND" in upper or "DON'T UNDERSTAND" in upper:
        tips.append("Unilingua syntax reads like English: define with `DEFINE ... END FUNCTION`, then invoke with `CALL ...`.")

    if not tips:
        tips.append("Start with a small typed function, run `check --strict`, then iterate from the first diagnostic.")
    return tips


def _humanize_ollama_error(error_text: str) -> str:
    text = (error_text or "").strip()
    lower = text.lower()
    if "model" in lower and "not found" in lower:
        return (
            "Ollama reported the selected model as not found. "
            "Verify `UNILINGUA_OLLAMA_CHAT_MODEL` exactly matches an installed model name."
        )
    if "404" in lower:
        return (
            "Ollama returned HTTP 404. This can be an endpoint/API mismatch or routing issue, "
            "not necessarily a missing model. Verify base URL and Ollama API compatibility."
        )
    if "connection refused" in lower or "failed to establish" in lower:
        return "Could not connect to Ollama. Ensure the Ollama service is running and reachable at UNILINGUA_OLLAMA_URL."
    return f"Ollama error: {text}"


def _recheck_answer_against_docs(
    question: str,
    draft_answer: str,
    context_chunks: list[dict[str, str]],
    model_name: str,
) -> tuple[str, str]:
    """Re-validate and optionally revise an answer using docs context.

    Returns: (final_answer, verification_note)
    """
    context_text = "\n\n".join(
        [
            f"[{item['source']} :: {item['section']}]\n{item['text'][:1100]}"
            for item in context_chunks
        ]
    )
    prompt = (
        "You are a strict Unilingua documentation verifier. "
        "Compare the draft answer against docs context and fix any mismatch. "
        "Keep final answer concise and Unilingua-syntax-correct when code is shown.\n"
        "Additional constraints:\n"
        "- Keep explanation aligned to provided code only.\n"
        "- Do not introduce unrelated constructs.\n"
        "- Use plain text (no LaTeX/math formatting).\n"
        "- For snippet explanation requests, prefer step-by-step bullets.\n\n"
        "Return JSON with keys:\n"
        "- verdict: one of exact|revised|uncertain\n"
        "- final_answer: corrected answer text\n"
        "- note: one short sentence on what was verified/fixed\n\n"
        f"Question:\n{question}\n\n"
        f"Draft answer:\n{draft_answer}\n\n"
        f"Docs context:\n{context_text}"
    )
    payload = {
        "model": _normalize_model_name(model_name or DEFAULT_OLLAMA_CHAT_MODEL),
        "prompt": prompt,
        "stream": False,
        "format": "json",
    }
    base_url, _, _, _ = _current_ollama_config()
    ollama_timeout = _safe_timeout_seconds(os.environ.get("UNILINGUA_OLLAMA_TIMEOUT_SECONDS"))
    data = _request_json(f"{base_url.rstrip('/')}/api/generate", payload, timeout_seconds=ollama_timeout)
    raw = str(data.get("response") or "").strip()
    if not raw:
        return draft_answer, "Verifier returned empty output; keeping draft answer."

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return draft_answer, "Verifier output was not valid JSON; keeping draft answer."

    final_answer = str(parsed.get("final_answer") or "").strip()
    note = str(parsed.get("note") or "").strip()
    verdict = str(parsed.get("verdict") or "").strip().lower()

    if not final_answer:
        return draft_answer, "Verifier returned no corrected answer; keeping draft answer."

    if verdict not in {"exact", "revised", "uncertain"}:
        verdict = "revised"
    note_text = note or f"Verifier verdict: {verdict}."
    return final_answer, note_text


def _fallback_answer(question: str, code: str, context_chunks: list[dict[str, str]]) -> str:
    tips = _local_code_help(question, code)

    lines = [
        "Ollama is unavailable right now, so here is docs-grounded guidance from local retrieval:",
        "",
        f"Question: {question}",
        "",
    ]
    if code.strip():
        lines.append("Code summary help:")
        for tip in tips:
            lines.append(f"- {tip}")
        lines.append("")

    for idx, chunk in enumerate(context_chunks[:3], start=1):
        lines.append(f"{idx}. {chunk['source']} :: {chunk['section']}")
        preview = " ".join(chunk["text"].split())
        lines.append(f"   {preview[:320]}")

    if code.strip() and "FIBONACCI" in (question + "\n" + code).upper():
        lines.append("")
        lines.append("Canonical Unilingua Fibonacci example:")
        lines.append("```unilingua")
        lines.append("DEFINE fibonacci(n: int) -> int")
        lines.append("    IF n <= 1")
        lines.append("        RETURN n")
        lines.append("    ELSE")
        lines.append("        RETURN CALL fibonacci WITH n - 1 + CALL fibonacci WITH n - 2")
        lines.append("    END IF")
        lines.append("END FUNCTION")
        lines.append("SET num TO 8")
        lines.append("PRINT \"Fibonacci of \" + num + \" is: \" + CALL fibonacci WITH num")
        lines.append("```")

    lines.append("")
    lines.append("Tip: verify Ollama URL/model settings and API compatibility; fallback guidance is shown while chat calls fail.")
    return "\n".join(lines)


@app.route("/health", methods=["GET"])
def health() -> tuple[dict[str, str], int]:
    return {"status": "ok"}, 200


@app.route("/docs_index", methods=["GET"])
def docs_index():
    if not DOCS_DIR.exists():
        return jsonify({"status": "error", "message": "Docs directory not found", "docs": []}), 404

    docs = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        docs.append(
            {
                "name": path.name,
                "title": path.stem.replace("_", " "),
            }
        )
    return jsonify({"status": "ok", "docs": docs})


@app.route("/docs_file", methods=["GET"])
def docs_file():
    name = (request.args.get("name") or "").strip()
    if not name:
        return jsonify({"status": "error", "message": "Missing docs filename"}), 400

    doc_path = _safe_doc_path(name)
    if doc_path is None:
        return jsonify({"status": "error", "message": f"Invalid docs filename: {name}"}), 404

    content = doc_path.read_text(encoding="utf-8")
    return jsonify(
        {
            "status": "ok",
            "name": doc_path.name,
            "title": doc_path.stem.replace("_", " "),
            "content": content,
        }
    )


@app.route("/run_interpreter", methods=["POST"])
def run_interpreter():
    start_time = perf_counter()
    data = request.get_json(force=True, silent=True) or {}
    bbl_text = data.get("bblText", "")
    lang = data.get("lang", "python")
    if lang not in ALLOWED_LANGS:
        return jsonify({"status": "error", "diagnostics": [f"Unsupported language: {lang}"]}), 400

    artifact_paths = _make_ide_run_artifact_paths(lang)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        source = tmp_path / "program.uni"
        source.write_text(bbl_text, encoding="utf-8")
        artifact_paths["source"].write_text(bbl_text, encoding="utf-8")

        try:
            check_result = subprocess.run(  # nosec B603 - fixed executable and trusted argument vector
                [sys.executable, str(INTERPRETER), str(source), "check", "--strict"],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
                env=_interpreter_env(),
            )
        except subprocess.TimeoutExpired:
            return jsonify(
                {
                    "status": "error",
                    "diagnostics": ["Validation timed out after 20s."],
                    "compiledCode": "",
                    "executionOutput": "Validation timed out.",
                    "outputLines": ["Validation timed out."],
                }
            )

        diagnostics = []
        if check_result.stderr.strip():
            diagnostics.extend(check_result.stderr.strip().splitlines())
        if check_result.stdout.strip() and "No syntax problems found." not in check_result.stdout:
            diagnostics.extend(check_result.stdout.strip().splitlines())

        type_hints = _derive_type_hints(bbl_text=bbl_text, diagnostics=diagnostics, lang=lang)

        if check_result.returncode != 0:
            return jsonify(
                {
                    "status": "error",
                    "diagnostics": diagnostics or ["Validation failed."],
                    "typeHints": type_hints,
                    "compiledCode": "",
                    "executionOutput": "Validation failed. Fix diagnostics and run again.",
                    "outputLines": ["Validation failed."] + (diagnostics or []),
                }
            )

        try:
            compile_result = subprocess.run(  # nosec B603 - fixed executable and trusted argument vector
                [sys.executable, str(INTERPRETER), str(source), lang, "-o", str(tmp_path / output_name(lang))],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
                env=_interpreter_env(),
            )
        except subprocess.TimeoutExpired:
            return jsonify(
                {
                    "status": "error",
                    "diagnostics": diagnostics,
                    "compiledCode": "",
                    "executionOutput": "Compilation or execution timed out after 20s.",
                    "outputLines": ["Compilation or execution timed out after 20s."],
                    "timing": 20.0,
                }
            )

        end_time = perf_counter()
        elapsed_time = round(end_time - start_time, 3)

        generated = tmp_path / output_name(lang)
        compiled_code = generated.read_text(encoding="utf-8").splitlines() if generated.exists() else []
        execution_output = []
        if compile_result.stdout.strip():
            execution_output.extend(compile_result.stdout.strip().splitlines())
        if compile_result.stderr.strip():
            execution_output.extend(compile_result.stderr.strip().splitlines())

        diagnostics_out = list(diagnostics)
        if compile_result.returncode != 0 and execution_output:
            # Promote runtime/compile failure lines so the Diagnostics tab has actionable detail.
            max_lines = 20
            diagnostics_out.extend(execution_output[:max_lines])
            if len(execution_output) > max_lines:
                diagnostics_out.append(f"... and {len(execution_output) - max_lines} more output line(s)")

        if lang in {"c", "cpp"} and compile_result.returncode != 0:
            execution_output.append(
                "Hint: Native C/C++ toolchain failed in this IDE run. "
                "Verify gcc/g++ (or clang/clang++) is installed, available on PATH, and works from the same shell/environment as the IDE backend."
            )
            diagnostics_out.append(
                "Hint: Native C/C++ toolchain failed in this IDE run. "
                "Verify gcc/g++ (or clang/clang++) is installed, available on PATH, and works from the same shell/environment as the IDE backend."
            )

        status = "ok" if compile_result.returncode == 0 else "error"

        compiled_text = "\n".join(compiled_code)
        runtime_text = "\n".join(execution_output)
        diagnostics_text = "\n".join(diagnostics_out)

        if compiled_text:
            artifact_paths["compiled"].write_text(compiled_text + "\n", encoding="utf-8")
        else:
            artifact_paths["compiled"].write_text("", encoding="utf-8")
        artifact_paths["runtime"].write_text(runtime_text, encoding="utf-8")
        artifact_paths["diagnostics"].write_text(diagnostics_text, encoding="utf-8")
        artifact_paths["metadata"].write_text(
            json.dumps(
                {
                    "status": status,
                    "lang": lang,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "source": _as_project_relative(artifact_paths["source"]),
                    "compiled": _as_project_relative(artifact_paths["compiled"]),
                    "runtime": _as_project_relative(artifact_paths["runtime"]),
                    "diagnostics": _as_project_relative(artifact_paths["diagnostics"]),
                    "sourceLineCount": len([line for line in bbl_text.splitlines() if line.strip()]),
                    "compiledLineCount": len(compiled_code),
                    "diagnosticCount": len(diagnostics_out),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        artifact_rel = {
            key: _as_project_relative(path)
            for key, path in artifact_paths.items()
        }

        execution_with_artifacts = list(execution_output)
        execution_with_artifacts.append(f"Artifacts saved to {artifact_rel['compiled']}")

        sequence_text = _build_sequence_text(
            bbl_text=bbl_text,
            lang=lang,
            diagnostics=diagnostics_out,
            compile_status_ok=(status == "ok"),
            compiled_code=compiled_code,
            execution_output=execution_with_artifacts,
        )
        return jsonify(
            {
                "status": status,
                "diagnostics": diagnostics_out,
                "typeHints": type_hints,
                "compiledCode": compiled_text,
                "executionOutput": "\n".join(execution_with_artifacts),
                "sequenceText": sequence_text,
                "outputLines": compiled_code + ["--- Execution Output ---"] + execution_with_artifacts,
                "artifacts": artifact_rel,
                "timing": elapsed_time,
            }
        )


@app.route("/ask_unilingua", methods=["POST"])
def ask_unilingua():
    data = request.get_json(force=True, silent=True) or {}
    question = str(data.get("question") or "").strip()
    code = str(data.get("code") or "").strip()
    if not code:
        code = _extract_unilingua_code_from_text(question)
    if not question:
        return jsonify({"status": "error", "message": "Question is required."}), 400

    context_chunks, retrieval_mode = _retrieve_doc_context(question, code=code)
    sources = [f"{item['source']}::{item['section']}" for item in context_chunks]

    try:
        answer, model_name, base_url, model_warning = _call_ollama_chat(question, code, context_chunks)
        if not answer:
            raise ValueError("Empty response from Ollama")
        try:
            checked_answer, verification_note = _recheck_answer_against_docs(
                question=question,
                draft_answer=answer,
                context_chunks=context_chunks,
                model_name=model_name,
            )
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as recheck_exc:
            checked_answer = answer
            verification_note = (
                "Draft answer returned; docs recheck step failed and was skipped: "
                f"{_humanize_ollama_error(str(recheck_exc))}"
            )
        return jsonify(
            {
                "status": "ok",
                "answer": checked_answer,
                "sources": sources,
                "retrievalMode": retrieval_mode,
                "model": model_name,
                "ollamaUrl": base_url,
                "verification": verification_note,
                "warning": model_warning,
            }
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
        fallback = _fallback_answer(question, code, context_chunks)
        warning = _humanize_ollama_error(str(exc))
        return jsonify(
            {
                "status": "ok",
                "answer": fallback,
                "sources": sources,
                "retrievalMode": retrieval_mode,
                "model": "fallback-docs-only",
                "verification": "Ollama unavailable; generated local docs-grounded fallback guidance.",
                "warning": warning,
            }
        )


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/<path:path>")
def serve_static(path):
    return send_from_directory(STATIC_DIR, path)


if __name__ == "__main__":
    debug_enabled = os.environ.get("UNILINGUA_IDE_DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=debug_enabled)
