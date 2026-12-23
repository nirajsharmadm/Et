"""Hard wall-clock deadline for a single static crawl subprocess."""
import json
import subprocess
import sys


class WorkerTimeout(Exception):
    pass


class WorkerFailure(Exception):
    pass


def invoke_worker(url: str, timeout: float = 35, command: list[str] | None = None) -> dict:
    """Kill and reap the worker even if DNS or socket operations get stuck.

    The default worker executes static Python only, never website JavaScript.
    The URL travels via stdin, not the process command line.
    """
    return invoke_json_worker({"url": url}, timeout, command or [sys.executable, "-m", "et.scan_worker"])


def invoke_json_worker(payload: dict, timeout: float, command: list[str]) -> dict:
    try:
        result = subprocess.run(
            command,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise WorkerTimeout("Website scan exceeded its time limit.") from None
    except (OSError, UnicodeError):
        raise WorkerFailure("Scanner worker unavailable.") from None
    if result.returncode != 0:
        raise WorkerFailure("Scanner worker failed.")
    try:
        payload = json.loads(result.stdout)
        if not isinstance(payload, dict):
            raise ValueError
        return payload
    except ValueError:
        raise WorkerFailure("Scanner worker returned an invalid response.") from None
