#!/usr/bin/env python3
"""Read native OpenSpec apply instructions and print a scoped OMX handoff.

Run in the leader checkout. No writes, agent launches, approvals or task updates.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def handoff(data, root, selected):
    state = data["state"]
    if state == "blocked":
        raise ValueError(data.get("instruction", "OpenSpec apply is blocked"))
    if state not in {"ready", "all_done"}:
        raise ValueError(f"Unknown OpenSpec apply state: {state}")
    if data.get("unavailableTrackingFiles"):
        raise ValueError("OpenSpec reports unreadable task files")

    tasks = data["tasks"]
    pending = {str(task["id"]) for task in tasks if not task["done"]}
    if selected and not set(selected) <= pending:
        raise ValueError("Selected task IDs must exist and be incomplete")
    if state == "ready" and not pending:
        raise ValueError("No tracked pending tasks; inspect the native apply output")

    def relative(path):
        # Worker checkouts may use a different absolute directory.
        return Path(path).resolve().relative_to(root).as_posix()

    context_files = {
        name: [relative(path) for path in ([paths] if isinstance(paths, str) else paths)]
        for name, paths in data["contextFiles"].items()
    }
    for task in tasks:
        if task.get("sourcePath"):
            task["sourcePath"] = relative(task["sourcePath"])

    result = {
        "changeName": data["changeName"],
        "schemaName": data["schemaName"],
        "state": state,
        "contextFiles": context_files,
        "tasks": tasks,
        "dispatchTaskIds": [
            str(task["id"]) for task in tasks
            if str(task["id"]) in pending and (not selected or str(task["id"]) in selected)
        ] if state == "ready" else [],
        "instruction": data["instruction"],
    }
    for key in ("progress", "context", "operationGuidance", "lifecycle", "warnings", "references"):
        if key in data:
            result[key] = data[key]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("change", help="Existing active OpenSpec change ID")
    parser.add_argument("--task", action="append", default=[], help="Native pending task ID; repeat for a bundle")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    try:
        raw = subprocess.check_output(
            ["openspec", "instructions", "apply", "--change", args.change, "--json"],
            cwd=root, text=True,
        )
        result = handoff(json.loads(raw), root, args.task)
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError) as exc:
        print(f"OpenSpec handoff unavailable: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
