import os
import socket
import subprocess
import sys
import time
import webbrowser


def find_port(preferred=5000):
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("No free local port found for the Babel IDE")


def start_babel_ide():
    port = int(os.environ.get("PORT") or find_port())
    env = os.environ.copy()
    env["PORT"] = str(port)

    server_process = subprocess.Popen(
        [sys.executable, "ide/backend_server.py"],
        env=env,
    )

    time.sleep(2)
    url = f"http://127.0.0.1:{port}/"
    webbrowser.open(url)

    print(f"Babel IDE started at {url}")
    print("Press Ctrl+C to stop.")

    try:
        server_process.wait()
    except KeyboardInterrupt:
        server_process.terminate()
        print("Server stopped.")


if __name__ == "__main__":
    start_babel_ide()
