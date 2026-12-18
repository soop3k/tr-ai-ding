"""Generate or check the sparse adjacency matrix from the canonical graph."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def generate(graph: dict) -> dict:
    cells: dict = {}
    seen: set[str] = set()
    nodes = [node["id"] for node in graph["nodes"]]
    if len(nodes) != len(set(nodes)):
        raise ValueError("Duplicate node IDs")
    for e in graph["edges"]:
        if e["id"] in seen or e["source"] not in nodes or e["target"] not in nodes:
            raise ValueError(f"Invalid edge {e['id']}")
        seen.add(e["id"])
        cells.setdefault(e["source"], {}).setdefault(e["target"], []).append({
            "rule_id": e["id"], "type": e["type"], "weight": e["base_weight"],
            "timeframe_relation": e["timeframe_relation"],
            "enabled_by_default": e["enabled_by_default"],
        })
    return {
        "schema_version": graph["schema_version"],
        "rule_set_version": graph["rule_set_version"],
        "row_axis": "source evidence",
        "column_axis": "target occurrence",
        "node_order": nodes,
        "absent_cell": "UNKNOWN_NOT_NEUTRAL",
        "cells": cells,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    graph = json.loads((ROOT / "graph.v1.json").read_text(encoding="utf-8"))
    matrix_path = ROOT / "matrix.v1.json"
    result = generate(graph)
    if args.check:
        if result != json.loads(matrix_path.read_text(encoding="utf-8")):
            raise SystemExit("Matrix differs from graph")
        print(f"OK: {len(graph['nodes'])} nodes, {len(graph['edges'])} rules")
    else:
        matrix_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
