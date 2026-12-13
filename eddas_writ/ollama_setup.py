"""Local Ollama preflight for the optional AI experience."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request


DEFAULT_HOST = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:4b"


def model_names(host=DEFAULT_HOST, timeout=1.5):
    request = urllib.request.Request(host.rstrip("/") + "/api/tags", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        return {item.get("name") or item.get("model") for item in data.get("models", [])}
    except (OSError, ValueError, urllib.error.URLError, json.JSONDecodeError):
        return None


def wait_for_server(host=DEFAULT_HOST, timeout=15, sleep=time.sleep):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if model_names(host) is not None:
            return True
        sleep(0.5)
    return False


def ensure(model=DEFAULT_MODEL, host=DEFAULT_HOST, yes=False, input_fn=input,
           run=subprocess.run, popen=subprocess.Popen, output=print):
    executable = shutil.which("ollama")
    if not executable:
        output("Ollama is not installed. Starting in offline rules mode.")
        output("Install Ollama from https://ollama.com/download to enable local AI.")
        return False

    names = model_names(host)
    if names is None:
        output("Starting the local Ollama server...")
        try:
            popen([executable, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            output(f"Could not start Ollama: {exc}. Starting in offline rules mode.")
            return False
        if not wait_for_server(host):
            output("Ollama did not become ready. Starting in offline rules mode.")
            return False
        names = model_names(host) or set()

    if model in names:
        output(f"Ollama is ready with model {model}.")
        return True

    output(f"Required Ollama model {model!r} is not installed.")
    output("The model download may be large and uses local disk and bandwidth.")
    if not yes:
        try:
            answer = input_fn("Download it now? [Y/n] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = "n"
        if answer not in ("", "y", "yes"):
            output("Continuing in offline rules mode.")
            return False
    output(f"Downloading {model}...")
    result = run([executable, "pull", model], check=False)
    if result.returncode != 0:
        output("Model download failed. Continuing in offline rules mode.")
        return False
    output(f"Ollama is ready with model {model}.")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepare optional local Ollama support")
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL", DEFAULT_MODEL))
    parser.add_argument("--host", default=os.getenv("OLLAMA_HOST", DEFAULT_HOST))
    parser.add_argument("--yes", action="store_true", help="Download a missing model without prompting")
    args = parser.parse_args(argv)
    return 0 if ensure(args.model, args.host, args.yes) else 2


if __name__ == "__main__":
    raise SystemExit(main())
