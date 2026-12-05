"""Change one policy or lock property in an isolated foundation fixture."""

import json
import re
import sys
from pathlib import Path


def replace_once(path, pattern, replacement):
    contents, count = re.subn(pattern, replacement, path.read_text(), count=1, flags=re.MULTILINE)
    if count != 1:
        raise ValueError(f"{path}: fixture mutation did not match")
    path.write_text(contents)


def compose_fixture(root, mutation):
    service = {
        "build": {"context": ".", "dockerfile": "infrastructure/foundation/Dockerfile"},
        "image": "${CHECK_SERVICE_IMAGE}",
        "read_only": True,
        "security_opt": ["no-new-privileges:true"],
        "cap_drop": ["ALL"],
        "network_mode": "none",
    }
    services = {
        "foundation-check": service,
        "postgres": {"image": "scratch@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"},
        "kafka": {"image": "scratch@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"},
        "backend": {"image": "scratch@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"},
        "ingress": {"image": "scratch@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"},
    }
    if mutation == "extra-service":
        services["outside-scope"] = {"image": "scratch", "profiles": ["future"]}
    elif mutation == "mutable-external-image":
        services["postgres"]["image"] = "postgres:16.6-alpine"
    elif mutation == "missing-no-new-privileges":
        del service["security_opt"]
    else:
        service.update({
            "comment": {},
            "published-port": {"ports": ["127.0.0.1:8080:80"]},
            "socket-mount": {"volumes": ["/var/run/docker.sock:/tmp/test.sock:ro"]},
            "writable-root": {"read_only": False},
            "added-capability": {"cap_add": ["NET_RAW"]},
            "relaxed-cap-drop": {"cap_drop": ["NET_RAW"]},
        }[mutation])
    contents = json.dumps({"services": services}, indent=2)
    # Compose accepts a JSON document with a YAML comment.
    (root / "compose.yml").write_text(f'# ports: ["8080:80"]\n{contents}\n')


def drift_lock(root, mutation):
    requirements = root / "backend/requirements"
    if mutation == "python-pin":
        pin = next(line for line in (requirements / "base.in").read_text().splitlines()
                   if "==" in line and not line.lstrip().startswith("#"))
        name, version = pin.strip().split("==", 1)
        replace_once(requirements / "base.txt", rf"^(?i:{re.escape(name)}=={re.escape(version)})\b",
                     f"{name}=={version}.999999")
    elif mutation == "python-hash":
        replace_once(requirements / "base.txt", r"sha256:[0-9a-f]{64}\b", "sha256:0123")
    elif mutation == "python-include":
        replace_once(requirements / "dev.txt", r"^-r\s+base\.txt\s*$", "-r unrelated.txt\n")
    else:
        path = root / "frontend/package-lock.json"
        lock = json.loads(path.read_text())
        root_package = lock["packages"][""]
        dependency = next(iter(root_package["dependencies"]))
        if mutation == "npm-root":
            del root_package["dependencies"][dependency]
        elif mutation == "npm-integrity":
            del lock["packages"][f"node_modules/{dependency}"]["integrity"]
        else:
            raise ValueError(f"Unknown lock mutation: {mutation}")
        path.write_text(json.dumps(lock) + "\n")


if __name__ == "__main__":
    root_arg, kind, scenario = sys.argv[1:]
    mutation_function = {"compose": compose_fixture, "lock": drift_lock}[kind]
    mutation_function(Path(root_arg), scenario)
