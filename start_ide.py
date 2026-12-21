import argparse
import os
import socket
import subprocess  # nosec B404 - needed to launch local backend process
import sys
import time
import webbrowser
from pathlib import Path


def find_port(preferred: int = 5000, span: int = 50) -> int:
    for port in range(preferred, preferred + span):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("No free local port found for the Unilingua IDE")


def wait_for_server(host: str, port: int, timeout_seconds: float = 12.0) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            if sock.connect_ex((host, port)) == 0:
                return True
        time.sleep(0.2)
    return False


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Start the Unilingua IDE backend and open the browser.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host for local IDE URL (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, help="Port for IDE backend (default: auto-find from 5000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser")
    parser.add_argument("--debug", action="store_true", help="Enable Flask debug mode for IDE backend")
    return parser.parse_args(argv)


def load_dotenv_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists() or not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    return values


def stop_process(server_process: subprocess.Popen) -> None:
    if server_process.poll() is not None:
        return
    server_process.terminate()
    try:
        server_process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        server_process.kill()
        server_process.wait(timeout=2)


def start_unilingua_ide(host: str = "127.0.0.1", port: int | None = None, open_browser: bool = True, debug: bool = False) -> int:
    resolved_port = int(port or os.environ.get("PORT") or find_port())
    env = os.environ.copy()
    dotenv_values = load_dotenv_file(Path(__file__).resolve().parent / ".env")
    for key, value in dotenv_values.items():
        if key.startswith("UNILINGUA_"):
            env[key] = value
        else:
            env.setdefault(key, value)
    env["PORT"] = str(resolved_port)
    if debug:
        env["UNILINGUA_IDE_DEBUG"] = "1"
    backend_server = Path(__file__).resolve().parent / "ide" / "backend_server.py"

    if not backend_server.exists():
        print(f"Could not find backend server at: {backend_server}")
        return 1

    url = f"http://{host}:{resolved_port}/"
    print("Starting Unilingua IDE...")
    print(f"  Backend script: {backend_server}")
    print(f"  URL: {url}")

    server_process = subprocess.Popen(  # nosec B603 - fixed executable and local script path
        [sys.executable, str(backend_server)],
        env=env,
    )

    ready = wait_for_server(host, resolved_port)
    if not ready:
        stop_process(server_process)
        print("Unilingua IDE failed to start in time.")
        print("Tip: check Flask dependencies and whether another process is using the port.")
        return 1

    if open_browser:
        webbrowser.open(url)

    print(f"Unilingua IDE is running at {url}")
    print("What you can do now:")
    print("  • Write Unilingua code and run it against any target language")
    print("  • Check diagnostics and inspect generated target code")
    print("  • Explore built-in examples, including classes and memory helpers")
    print("  • Use AI Tutor tab for docs-grounded Q&A (Ollama + embeddings)")
    print("    - Optional env vars:")
    print("      UNILINGUA_OLLAMA_URL=http://127.0.0.1:11434")
    print("      UNILINGUA_OLLAMA_CHAT_MODEL=llama3.1")
    print("      UNILINGUA_OLLAMA_EMBED_MODEL=nomic-embed-text")
    print("      UNILINGUA_OLLAMA_TIMEOUT_SECONDS=120")
    print("Press Ctrl+C to stop.")

    try:
        server_process.wait()
    except KeyboardInterrupt:
        stop_process(server_process)
        print("Server stopped.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return start_unilingua_ide(
            host=args.host,
            port=args.port,
            open_browser=not args.no_browser,
            debug=args.debug,
        )
    except KeyboardInterrupt:
        print("Interrupted.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
