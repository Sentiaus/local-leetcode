import json
import os
import resource
import signal
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TIMEOUT_SECONDS = 2
MEMORY_LIMIT_BYTES = 256 * 1024 * 1024
FILE_SIZE_LIMIT_BYTES = 1 * 1024 * 1024
MAX_OUTPUT_CHARS = 1_000_000
MAX_CONCURRENT_RUNS = 2

run_slots = threading.BoundedSemaphore(MAX_CONCURRENT_RUNS)


def limit_resources():
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES))


def run_python(code, stdin):
    with tempfile.TemporaryDirectory() as work_dir:
        script_path = os.path.join(work_dir, "main.py")
        with open(script_path, "w") as file:
            file.write(code)

        started = time.monotonic()
        process = subprocess.Popen(
            ["python", "-I", script_path],
            cwd=work_dir,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            preexec_fn=limit_resources,
            start_new_session=True,
        )
        timed_out = False
        try:
            stdout, stderr = process.communicate(stdin, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
        duration_ms = round((time.monotonic() - started) * 1000)

        # The script may have left background child processes running.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    return {
        "stdout": stdout[:MAX_OUTPUT_CHARS],
        "stderr": stderr[:MAX_OUTPUT_CHARS],
        "exit_code": process.returncode,
        "timed_out": timed_out,
        "duration_ms": duration_ms,
    }


class RunnerHandler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/run":
            self.send_json(404, {"error": "Not found"})
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            request = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            self.send_json(400, {"error": "Body is not valid JSON"})
            return
        if not isinstance(request, dict) or not isinstance(request.get("code"), str):
            self.send_json(400, {"error": "'code' must be a string"})
            return
        stdin = request.get("stdin", "")
        if not isinstance(stdin, str):
            self.send_json(400, {"error": "'stdin' must be a string"})
            return
        with run_slots:
            result = run_python(request["code"], stdin)
        self.send_json(200, result)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8001), RunnerHandler)
    server.serve_forever()
