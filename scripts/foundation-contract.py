#!/usr/bin/env python3
"""Check the A0 foundation snapshot without package managers or Docker."""

import argparse
import base64
import binascii
import json
import operator
import re
import sys
import tomllib
from pathlib import Path
from typing import NoReturn

FOUNDATION_DOCKERFILE = "infrastructure/foundation/Dockerfile"
CONTAINER_ENTRYPOINT = "infrastructure/foundation/scripts/check-foundation.sh"
APPROVED_COMPOSE_SERVICES = frozenset(
    {"foundation-check", "postgres", "kafka", "backend", "ingress"}
)
APPROVED_PYTHON_BASE = "python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89"
PYTHON_BUILD_BACKEND = "setuptools==84.2.1"
PYTHON_BUILD_BACKEND_IMPL = "setuptools.build_meta"
DOCKERFILE_STAGE = re.compile(
    r"^[ \t]*FROM[ \t]+(?:--platform=\S+[ \t]+)?\S+"
    r"(?:[ \t]+AS[ \t]+(\S+))?[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
REQUIRED_FILES = (
    ".env.example",
    ".dockerignore",
    "compose.yml",
    "Makefile",
    "infrastructure/README.md",
    FOUNDATION_DOCKERFILE,
    CONTAINER_ENTRYPOINT,
    "backend/pyproject.toml",
    "backend/requirements/base.in",
    "backend/requirements/dev.in",
    "backend/requirements/base.txt",
    "backend/requirements/dev.txt",
    "backend/requirements/build.in",
    "backend/requirements/build.txt",
    "frontend/package.json",
    "frontend/package-lock.json",
    "scripts/check-foundation.sh",
    "scripts/foundation-contract.py",
)
CONTEXT_REQUIRED_FILES = REQUIRED_FILES

# The foundation uses exact Python pins and pip-compile hash continuations.
PYTHON_NAME = r"[a-z0-9](?:[a-z0-9._-]*[a-z0-9])?"
PYTHON_VERSION = (
    r"v?(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*"
    r"(?:[-_.]?(?:a|b|c|rc|alpha|beta|pre|preview)[-_.]?[0-9]*)?"
    r"(?:(?:-[0-9]+)|(?:[-_.]?(?:post|rev|r)[-_.]?[0-9]*))?"
    r"(?:[-_.]?dev[-_.]?[0-9]*)?(?:\+[a-z0-9]+(?:[-_.][a-z0-9]+)*)?"
)
PYTHON_PIN = re.compile(
    rf"(?P<name>{PYTHON_NAME})(?P<extras>\[{PYTHON_NAME}(?:\s*,\s*{PYTHON_NAME})*\])?"
    rf"\s*==\s*(?P<version>{PYTHON_VERSION})(?:\s*;\s*(?P<marker>\S.*))?",
    re.IGNORECASE | re.ASCII,
)
PYTHON_INCLUDE = re.compile(r"(?:-r\s+|--requirement[=\s]+)(\S+)")
PYTHON_HASH = re.compile(r"--hash=sha256:[0-9a-fA-F]{64}")
# Required dependency records from the A0 pip-compile locks for Python 3.12 on Linux.
# Review these relationships when the approved Python pins or target platform change.
PYTHON_LOCK_DEPENDENCIES = {
    "django": ("asgiref", "sqlparse"),
    "djangorestframework": ("django",),
    "librt": ("mypy-extensions",),
    "mypy": ("ast-serialize", "librt", "mypy-extensions", "pathspec", "typing-extensions"),
    "pytest": ("iniconfig", "packaging", "pluggy", "pygments"),
    "pytest-django": ("pytest",),
}
NPM_COMPONENT = r"0|[1-9][0-9]*"
NPM_IDENTIFIER = r"[0-9A-Za-z-]+"
NPM_PIN = re.compile(
    rf"(?:{NPM_COMPONENT})(?:\.(?:{NPM_COMPONENT})){{2}}"
    rf"(?:-{NPM_IDENTIFIER}(?:\.{NPM_IDENTIFIER})*)?"
    rf"(?:\+{NPM_IDENTIFIER}(?:\.{NPM_IDENTIFIER})*)?"
)
NPM_PARTIAL = re.compile(
    rf"v?(?P<core>(?:{NPM_COMPONENT}|[xX*])(?:\.(?:{NPM_COMPONENT}|[xX*])){{0,2}})"
    rf"(?:-(?P<pre>{NPM_IDENTIFIER}(?:\.{NPM_IDENTIFIER})*))?"
    rf"(?:\+{NPM_IDENTIFIER}(?:\.{NPM_IDENTIFIER})*)?"
)
NPM_COMPARISON = {
    "=": operator.eq, ">": operator.gt, ">=": operator.ge,
    "<": operator.lt, "<=": operator.le,
}
# Native optional packages required by the approved Linux x64 musl lock.
NPM_TARGET_DEPENDENCIES = {
    "esbuild": "@esbuild/linux-x64",
    "rollup": "@rollup/rollup-linux-x64-musl",
}
NPM_GROUPS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
SRI_LENGTHS = {"sha1": 20, "sha256": 32, "sha384": 48, "sha512": 64}
IMMUTABLE_IMAGE = re.compile(r"^.+@sha256:[0-9a-f]{64}$", re.IGNORECASE)

NpmVersion = tuple[tuple[int, ...], bool, tuple[tuple[int, int | str], ...]]
NpmComparator = tuple[str, NpmVersion]


class ContractError(Exception):
    """Report a failed check with the repository-relative artifact name."""


def fail(artifact: str, message: str) -> NoReturn:
    """Raise a contract error with an artifact-relative diagnostic."""
    raise ContractError(f"{artifact}: {message}")


def read_text(root, artifact):
    try:
        return (root / artifact).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        fail(artifact, f"cannot read input ({type(error).__name__})")


def load_object(text, artifact, parse):
    try:
        data = parse(text)
    except ValueError as error:
        fail(artifact, f"cannot parse input ({error})")
    if not isinstance(data, dict):
        fail(artifact, "expected an object")
    return data


def python_pin(text, artifact):
    match = PYTHON_PIN.fullmatch(text)
    if match is None:
        fail(artifact, "expected an exact Python package pin")
    if match["extras"] is not None:
        fail(artifact, f"extras are unsupported in foundation pins ({match['name']})")
    name = re.sub(r"[-_.]+", "-", match["name"]).lower()
    return name, match["version"].lower(), match["marker"]


def requirement_lines(text, artifact):
    pending = ""
    for line in text.splitlines():
        line = re.split(r"^#|\s+#", line.strip(), maxsplit=1)[0].rstrip()
        if not line:
            continue
        if line.endswith("\\"):
            pending += line[:-1].rstrip() + " "
            continue
        yield pending + line
        pending = ""
    if pending:
        fail(artifact, "unterminated requirement continuation")


def python_requirements(root, filename, *, include=None):
    artifact = f"backend/requirements/{filename}"
    locked = filename.endswith(".txt")
    pins = {}
    seen = set()
    includes = []
    for line in requirement_lines(read_text(root, artifact), artifact):
        directive = PYTHON_INCLUDE.fullmatch(line)
        if directive:
            includes.append(directive[1])
            continue

        segments = re.split(r"\s+(?=--hash(?:=|\s|$))", line, maxsplit=1)
        name, version, marker = python_pin(segments[0], artifact)
        hashes = segments[1].split() if len(segments) == 2 else []
        if locked and (not hashes or any(not PYTHON_HASH.fullmatch(item) for item in hashes)):
            fail(artifact, f"{name} requires valid SHA-256 hash records")
        if not locked and (marker is not None or hashes):
            fail(artifact, f"{name} requires an unconditional direct input pin")
        if (name, marker) in seen:
            fail(artifact, f"duplicate requirement for {name}")
        seen.add((name, marker))
        if marker is None:
            pins[name] = version

    expected = [include] if include else []
    if includes != expected:
        fail(artifact, f"expected exactly one include of {include}" if include else "unexpected include")
    return pins


def check_python(root):
    artifact = "backend/pyproject.toml"
    pyproject = load_object(read_text(root, artifact), artifact, tomllib.loads)
    build_system = pyproject.get("build-system")
    if not isinstance(build_system, dict):
        fail(artifact, f"expected {PYTHON_BUILD_BACKEND} build backend")
    if (
        build_system.get("requires") != [PYTHON_BUILD_BACKEND]
        or build_system.get("build-backend") != PYTHON_BUILD_BACKEND_IMPL
    ):
        fail(artifact, f"expected {PYTHON_BUILD_BACKEND} build backend")
    build_in = root / "backend/requirements/build.in"
    build_txt = root / "backend/requirements/build.txt"
    if not build_in.is_file() or not build_txt.is_file():
        fail("backend/requirements/build.txt", "expected the build backend lock pair")
    build_pins = python_requirements(root, "build.in")
    build_lock = python_requirements(root, "build.txt")
    expected_build_pin = {"setuptools": "84.2.1"}
    if build_pins != expected_build_pin:
        fail("backend/requirements/build.in", "expected exactly setuptools==84.2.1")
    if build_lock != expected_build_pin:
        fail("backend/requirements/build.txt", "expected exactly locked setuptools==84.2.1")

    project = pyproject.get("project")
    deps = project.get("dependencies") if isinstance(project, dict) else None
    if not isinstance(deps, list) or not deps or any(not isinstance(pin, str) for pin in deps):
        fail(artifact, "expected a non-empty project.dependencies array of exact pins")

    project_pins = {}
    for requirement in deps:
        name, version, marker = python_pin(requirement.strip(), artifact)
        if marker is not None or name in project_pins:
            fail(artifact, f"expected one unconditional direct pin for {name}")
        project_pins[name] = version

    base_pins = python_requirements(root, "base.in")
    dev_pins = python_requirements(root, "dev.in", include="base.in")
    if base_pins != project_pins:
        fail("backend/requirements/base.in", f"direct pins disagree with {artifact}")
    base_lock = python_requirements(root, "base.txt")
    dev_lock = python_requirements(root, "dev.txt", include="base.txt")
    for filename, pins, lock in (
        ("base.txt", base_pins, base_lock),
        ("dev.txt", dev_pins, base_lock | dev_lock),
    ):
        for name, version in pins.items():
            if lock.get(name) != version:
                fail(f"backend/requirements/{filename}", f"expected locked direct pin {name}=={version}")
        for name in lock:
            for dependency in PYTHON_LOCK_DEPENDENCIES.get(name, ()):
                if dependency not in lock:
                    fail(
                        f"backend/requirements/{filename}",
                        f"{name} requires a locked dependency {dependency}",
                    )
    for name in base_lock.keys() & dev_lock.keys():
        if base_lock[name] != dev_lock[name]:
            fail("backend/requirements/dev.txt", f"{name} conflicts with the included base lock")


def valid_integrity(integrity):
    if not isinstance(integrity, str) or not integrity.split():
        return False
    for entry in integrity.split():
        algorithm, _, encoded = entry.partition("-")
        if algorithm not in SRI_LENGTHS:
            return False
        try:
            digest = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            return False
        if len(digest) != SRI_LENGTHS[algorithm]:
            return False
    return True


def npm_version_parts(text: str) -> tuple[NpmVersion, int]:
    """Parse a range operand or version and report the number of specified components."""
    match = NPM_PARTIAL.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid npm version {text!r}")
    parts = []
    for component in match["core"].split("."):
        if component in "xX*":
            break
        parts.append(int(component))
    precision = len(parts)
    core = tuple(parts + [0] * (3 - precision))
    pre: list[tuple[int, int | str]] = []
    if match["pre"]:
        if precision != 3:
            raise ValueError("prerelease requires a complete npm version")
        for identifier in match["pre"].split("."):
            if identifier.isdigit():
                if len(identifier) > 1 and identifier.startswith("0"):
                    raise ValueError("npm prerelease number has a leading zero")
                pre.append((0, int(identifier)))
            else:
                pre.append((1, identifier))
    # Stable releases sort after prereleases. Numeric prerelease identifiers sort first.
    return (core, not pre, tuple(pre)), precision


def npm_release_ceiling(version: NpmVersion, precision: int) -> NpmVersion:
    """Return the next release boundary, including its earliest prerelease."""
    core = version[0]
    pivot = precision - 1
    next_core = core[:pivot] + (core[pivot] + 1,) + (0,) * (3 - precision)
    return next_core, False, ((0, 0),)


def npm_comparators(prefix: str, operand: str) -> list[NpmComparator]:
    """Expand a single npm range operand into primitive comparisons."""
    version, precision = npm_version_parts(operand)
    if not precision:
        if prefix in ("<", ">"):
            return [("<", ((0, 0, 0), False, ((0, 0),)))]
        return []
    if prefix in ("~", "~>", "^"):
        if prefix == "^":
            first_nonzero = next((index + 1 for index, n in enumerate(version[0]) if n), 3)
            ceiling_precision = min(precision, first_nonzero)
        else:
            ceiling_precision = min(precision, 2)
        return [(">=", version), ("<", npm_release_ceiling(version, ceiling_precision))]
    if precision == 3:
        return [(prefix or "=", version)]

    ceiling = npm_release_ceiling(version, precision)
    boundary = (version[0], False, ((0, 0),))
    if prefix == ">":
        return [(">=", (ceiling[0], True, ()))]
    if prefix == "<=":
        return [("<", ceiling)]
    if prefix == "<":
        return [("<", boundary)]
    if prefix == ">=":
        return [(">=", version)]
    return [(">=", version), ("<", ceiling)]


def npm_comparator_set(expression: str) -> list[NpmComparator]:
    """Parse whitespace-separated comparisons or an inclusive hyphen range."""
    hyphen = re.fullmatch(r"(\S+)\s+-\s+(\S+)", expression)
    if hyphen:
        lower, lower_precision = npm_version_parts(hyphen[1])
        upper, upper_precision = npm_version_parts(hyphen[2])
        comparators: list[NpmComparator] = []
        if lower_precision:
            comparators.append((">=", lower))
        if upper_precision == 3:
            comparators.append(("<=", upper))
        elif upper_precision:
            comparators.append(("<", npm_release_ceiling(upper, upper_precision)))
        return comparators

    comparators = []
    for token in re.sub(r"([<>=~^])\s+(?=[v0-9xX*])", r"\1", expression).split():
        match = re.fullmatch(r"(<=|>=|~>|[=<>~^])?([^\s<>=~^]+)", token)
        if match is None:
            raise ValueError(f"invalid npm comparator {token!r}")
        comparators.extend(npm_comparators(match[1] or "=", match[2]))
    return comparators


def npm_version_satisfies(version: str, requirement: str) -> bool:
    """Check npm semver ranges without running npm in the offline validator."""
    try:
        candidate, precision = npm_version_parts(version)
        alternatives = [npm_comparator_set(branch.strip()) for branch in requirement.split("||")]
    except ValueError:
        return False
    if precision != 3:
        return False
    for comparators in alternatives:
        if not candidate[1] and not any(
            bound[0] == candidate[0] and not bound[1] for _, bound in comparators
        ):
            continue
        if all(NPM_COMPARISON[op](candidate, bound) for op, bound in comparators):
            return True
    return False


def locked_dependency(
    packages: dict[str, object], location: str, dependency: str
) -> object:
    """Resolve the nearest package record in the npm node_modules hierarchy."""
    while location:
        nested = f"{location}/node_modules/{dependency}"
        if nested in packages:
            return packages[nested]
        location, _, _ = location.rpartition("/node_modules/")
    return packages.get(f"node_modules/{dependency}")


def check_npm_edge(
    lock_path: str,
    location: str,
    dependency: str,
    requirement: object,
    resolved: object,
    *,
    optional: bool,
    peer: bool = False,
) -> None:
    """Check that a lock record satisfies an edge, allowing absent optional records."""
    kind = "peer " if peer else ""
    if resolved is None:
        if optional:
            return
        fail(lock_path, f"{location} requires a locked {kind}dependency {dependency}")
    version = resolved.get("version") if isinstance(resolved, dict) else None
    if (
        not isinstance(version, str)
        or not isinstance(requirement, str)
        or not npm_version_satisfies(version, requirement)
    ):
        fail(lock_path, f"{location} requires {kind}{dependency}@{requirement} (found {version!r})")


def check_npm(root: Path) -> None:
    """Validate npm pins, integrity records, and resolved dependency versions."""
    manifest_path = "frontend/package.json"
    lock_path = "frontend/package-lock.json"
    manifest = load_object(read_text(root, manifest_path), manifest_path, json.loads)
    lock = load_object(read_text(root, lock_path), lock_path, json.loads)
    packages = lock.get("packages")
    if lock.get("lockfileVersion") != 3 or not isinstance(packages, dict):
        fail(lock_path, "expected a version 3 npm packages lock")
    locked_root = packages.get("")
    if not isinstance(locked_root, dict):
        fail(lock_path, "missing npm root package record")
    for key in ("name", "version"):
        value = manifest.get(key)
        if not isinstance(value, str) or not value:
            fail(manifest_path, f"missing {key}")
        if locked_root.get(key) != value or lock.get(key) != value:
            fail(lock_path, f"root {key} disagrees with {manifest_path}")
    if locked_root.get("engines") != manifest.get("engines"):
        fail(lock_path, f"root engines disagree with {manifest_path}")

    for group in NPM_GROUPS:
        pins = manifest.get(group, {})
        if not isinstance(pins, dict):
            fail(manifest_path, f"{group} must be an object")
        if pins != locked_root.get(group, {}):
            fail(lock_path, f"root {group} disagree with {manifest_path}")
        for name, pin in pins.items():
            if not isinstance(pin, str) or NPM_PIN.fullmatch(pin) is None:
                fail(manifest_path, f"{name} requires an exact npm version")
            entry = packages.get(f"node_modules/{name}")
            if not isinstance(entry, dict) or entry.get("version") != pin:
                fail(lock_path, f"expected locked direct pin {name}@{pin}")

    for location, entry in packages.items():
        if not location:
            continue
        if not isinstance(entry, dict) or not isinstance(entry.get("version"), str):
            fail(lock_path, f"{location} requires a versioned package record")
        if not valid_integrity(entry.get("integrity")):
            fail(lock_path, f"{location} requires valid npm integrity")
        dependencies = entry.get("dependencies", {})
        optional = entry.get("optionalDependencies", {})
        if not isinstance(dependencies, dict) or not isinstance(optional, dict):
            fail(lock_path, f"{location} requires dependency maps")
        package = location.rsplit("node_modules/", 1)[-1]
        required_native = NPM_TARGET_DEPENDENCIES.get(package)
        if required_native is not None and required_native not in optional:
            fail(lock_path, f"{location} must declare the foundation dependency {required_native}")
        for dependency, requirement in (dependencies | optional).items():
            check_npm_edge(
                lock_path, location, dependency, requirement,
                locked_dependency(packages, location, dependency),
                optional=dependency in optional and dependency != required_native,
            )

        peers = entry.get("peerDependencies", {})
        peer_metadata = entry.get("peerDependenciesMeta", {})
        if not isinstance(peers, dict) or not isinstance(peer_metadata, dict):
            fail(lock_path, f"{location} requires peer dependency maps")
        # A peer must be installed alongside the declaring package or above it.
        parent, _, _ = location.rpartition("/node_modules/")
        for dependency, requirement in peers.items():
            metadata = peer_metadata.get(dependency, {})
            check_npm_edge(
                lock_path, location, dependency, requirement,
                locked_dependency(packages, parent, dependency),
                optional=isinstance(metadata, dict) and metadata.get("optional") is True,
                peer=True,
            )


def check_dockerignore(root: Path) -> None:
    """Require a deny-by-default build context with explicit snapshot exceptions."""
    artifact = ".dockerignore"
    rules = [
        line.strip()
        for line in read_text(root, artifact).removeprefix("\ufeff").split("\n")
        if line.strip() and not line.startswith("#")
    ]
    expected_exceptions = {f"!{path}" for path in CONTEXT_REQUIRED_FILES}
    if rules[:1] != ["*"] or set(rules[1:]) != expected_exceptions:
        fail(artifact, "expected '*' followed only by exact exceptions for required foundation files")


def dockerfile_instructions(root: Path) -> str:
    """Normalize comments and line continuations in the foundation Dockerfile."""
    instructions = read_text(root, FOUNDATION_DOCKERFILE)
    instructions = re.sub(r"(?m)^[ \t]*#.*$", "", instructions)
    return re.sub(r"\\[ \t]*\n[ \t\n]*", " ", instructions)


def check_dockerfile(root: Path) -> None:
    """Require the approved Python runtime and copied shell entrypoint."""
    instructions = dockerfile_instructions(root)
    stages = list(DOCKERFILE_STAGE.finditer(instructions))
    entrypoints = re.findall(
        r"^[ \t]*ENTRYPOINT[ \t]+(.+)$",
        instructions[stages[-1].end():] if stages else "",
        re.IGNORECASE | re.MULTILINE,
    )
    try:
        entrypoint = json.loads(entrypoints[-1]) if entrypoints else None
    except json.JSONDecodeError:
        entrypoint = None
    if entrypoint != ["/bin/sh", f"/contract/{CONTAINER_ENTRYPOINT}"]:
        fail(
            FOUNDATION_DOCKERFILE,
            f"expected the final runtime stage to run /contract/{CONTAINER_ENTRYPOINT}",
        )
    final_stage = instructions[stages[-1].start():stages[-1].end()] if stages else ""
    base_match = re.search(
        r"^[ \t]*FROM[ \t]+(?:--platform=\S+[ \t]+)?(\S+)",
        final_stage,
        re.IGNORECASE | re.MULTILINE,
    )
    if base_match is None or base_match[1] != APPROVED_PYTHON_BASE:
        fail(
            FOUNDATION_DOCKERFILE,
            f"expected the final runtime stage to use {APPROVED_PYTHON_BASE}",
        )


def check_container_entrypoint(root: Path) -> None:
    """Require the copied shell wrapper to execute and return the validator's status."""
    commands = []
    for line in read_text(root, CONTAINER_ENTRYPOINT).split("\n"):
        line = line.strip(" \t")
        if line and not line.startswith("#"):
            commands.append(line)
    invocation = (
        r"exec[ \t]+python3[ \t]+/contract/scripts/foundation-contract\.py"
        r"[ \t]+--root[ \t]+/contract"
    )
    # Keep the trampoline simple enough to verify without interpreting shell code.
    if commands[:1] == ["set -eu"]:
        commands = commands[1:]
    if len(commands) != 1 or re.fullmatch(invocation, commands[0]) is None:
        fail(CONTAINER_ENTRYPOINT, "expected to run the foundation validator for /contract via exec")


def check_snapshot(root):
    build_in = root / "backend/requirements/build.in"
    build_txt = root / "backend/requirements/build.txt"
    if not build_in.is_file() or not build_txt.is_file():
        fail("backend/requirements/build.txt", "expected the build backend lock pair")
    for artifact in REQUIRED_FILES:
        path = root / artifact
        if not path.is_file() or not path.resolve().is_relative_to(root):
            fail(artifact, "missing required foundation file within the snapshot")
    check_dockerignore(root)
    check_dockerfile(root)
    check_container_entrypoint(root)
    if not re.search(
        r"^\s*(?:export[ \t]+)?CHECK_SERVICE_IMAGE[ \t]*=[ \t]*[^#\s]",
        read_text(root, ".env.example"),
        re.MULTILINE,
    ):
        fail(".env.example", "missing CHECK_SERVICE_IMAGE assignment")
    check_python(root)
    check_npm(root)


def check_compose(root: Path, source: str) -> None:
    """Require the rendered Compose service to build and use the runtime image."""
    artifact = "compose.yml"
    config = load_object(source, artifact, json.loads)
    services = config.get("services")
    if not isinstance(services, dict) or set(services) != APPROVED_COMPOSE_SERVICES:
        fail(artifact, "expected exactly the approved A1 services")
    service = services["foundation-check"]
    if not isinstance(service, dict):
        fail(artifact, "expected a foundation-check service definition")

    for key in ("entrypoint", "command"):
        if service.get(key) is not None:
            fail(artifact, f"{key} override is forbidden for foundation-check")

    for key in (
        "ports", "volumes", "volumes_from", "tmpfs", "secrets", "configs", "devices",
        "use_api_socket", "privileged", "cap_add",
    ):
        if service.get(key):
            fail(artifact, f"{key} is forbidden for foundation-check")
    if service.get("pid") == "host":
        fail(artifact, "pid: host is forbidden for foundation-check")

    build = service.get("build")
    if not isinstance(build, dict):
        fail(artifact, "build must use the repository context and foundation Dockerfile")
    context = build.get("context")
    dockerfile = build.get("dockerfile")
    if (
        not isinstance(context, str)
        or Path(context).resolve() != root
        or not isinstance(dockerfile, str)
        or (root / dockerfile).resolve() != root / FOUNDATION_DOCKERFILE
        or build.get("dockerfile_inline")
        or build.get("additional_contexts")
        or build.get("privileged")
        or build.get("ssh")
        or build.get("secrets")
    ):
        fail(artifact, "build must use only the repository context and foundation Dockerfile")
    if "target" in build:
        stages = DOCKERFILE_STAGE.findall(dockerfile_instructions(root))
        target = build["target"]
        if (
            not isinstance(target, str)
            or not target
            or not stages
            or target.lower() != stages[-1].lower()
        ):
            fail(artifact, "build.target must select the final runtime stage")

    if service.get("read_only") is not True:
        fail(artifact, "read_only must be enabled")
    security = service.get("security_opt")
    if not isinstance(security, list) or not any(
        item in ("no-new-privileges", "no-new-privileges:true", "no-new-privileges=true")
        for item in security
    ):
        fail(artifact, "security_opt must enable no-new-privileges")
    if any(item in ("no-new-privileges:false", "no-new-privileges=false") for item in security):
        fail(artifact, "security_opt disables no-new-privileges")
    capabilities = service.get("cap_drop")
    if not isinstance(capabilities, list) or "ALL" not in capabilities:
        fail(artifact, "cap_drop must include ALL")
    if service.get("network_mode") != "none":
        fail(artifact, "network_mode must be none")
    if "user" in service:
        user = service["user"]
        if not isinstance(user, str) or re.fullmatch(r"0*[1-9][0-9]*(?::[0-9]+)?", user) is None:
            fail(artifact, "user override must specify a numeric non-root UID")

    for name, definition in services.items():
        if not isinstance(definition, dict):
            fail(artifact, f"expected a definition for service {name}")
        if definition.get("build") is None:
            image = definition.get("image")
            if not isinstance(image, str) or IMMUTABLE_IMAGE.fullmatch(image) is None:
                fail(artifact, f"external runtime images must use an immutable digest ({name})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="foundation snapshot root")
    parser.add_argument(
        "--compose-json", choices=["-"], metavar="-",
        help="check the host-side rendered Compose model from standard input",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        if args.compose_json:
            check_compose(root, sys.stdin.read())
            print("foundation Compose policy passed")
        else:
            check_snapshot(root)
            print("foundation contract passed")
    except ContractError as error:
        print(f"foundation contract failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
