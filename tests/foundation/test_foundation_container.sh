#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
work="$(mktemp -d /tmp/traiding-foundation-smoke-XXXXXXXX)"
suffix="$(basename "$work" | tr '[:upper:]' '[:lower:]')"
clean_project="$suffix-clean"
context_project="$suffix-context"
broken_project="$suffix-broken"
missing_project="$suffix-missing"
clean_image="$clean_project:smoke"
context_image="$context_project:smoke"
dockerfile=infrastructure/foundation/Dockerfile
service=foundation-check
images=()
containers=()
passed=0

docker_step() {
    local status=0
    printf '+ docker' >&2
    printf ' %q' "$@" >&2
    printf '\n' >&2
    docker "$@" || status=$?
    printf 'Docker exit %d (%s)\n' "$status" "$1" >&2
    return "$status"
}

cleanup() {
    local status=$? cleanup_status=0
    if (( ${#containers[@]} )); then
        docker_step container rm -f "${containers[@]}" || cleanup_status=1
    fi
    if (( ${#images[@]} )); then
        docker_step image rm "${images[@]}" || cleanup_status=1
    fi
    rm -rf -- "$work" || cleanup_status=1
    if (( status == 0 )); then
        status=$cleanup_status
    fi
    printf 'Container smoke scenarios passed: %d/5. Cleanup exit: %d. Suite exit: %d.\n' \
        "$passed" "$cleanup_status" "$status"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

record_pass() {
    passed=$((passed + 1))
    printf 'PASS %s\n' "$1"
}

write_override() {
    printf 'services:\n  foundation-check:\n    image: %s\n' "$2" > "$1"
}

write_override "$work/clean.yml" "$clean_image"
clean_compose=(compose --env-file "$root/.env.example" -p "$clean_project"
    -f "$root/compose.yml" -f "$work/clean.yml")
docker_step "${clean_compose[@]}" config --format json > "$work/compose.json"
docker_step "${clean_compose[@]}" build "$service"
images+=("$clean_image")
docker_step image inspect "$clean_image" > "$work/clean-image.json"

clean_container="$clean_project-check"
containers+=("$clean_container")
clean_status=0
docker_step "${clean_compose[@]}" run --no-deps -T --name "$clean_container" "$service" \
    > "$work/clean.log" 2>&1 || clean_status=$?
cat "$work/clean.log"
docker_step container inspect "$clean_container" > "$work/clean-container.json"
docker_step "${clean_compose[@]}" run --rm --no-deps -T --entrypoint python3 "$service" --version \
    > "$work/python-version.log"

python3 - "$work" "$root/$dockerfile" "$clean_status" <<'PY'
import json
import re
import sys
from pathlib import Path

work = Path(sys.argv[1])
services = json.loads((work / "compose.json").read_text())["services"]
image, = json.loads((work / "clean-image.json").read_text())
container, = json.loads((work / "clean-container.json").read_text())
print(f"Clean image ID {image['Id']}")
print(f"Clean container ID {container['Id']}, Compose exit {sys.argv[3]}, "
      f"container exit {container['State']['ExitCode']}")


def require(condition, label):
    if not condition:
        raise SystemExit(f"Isolation check failed: {label}")


entrypoint = ["/bin/sh", "/contract/infrastructure/foundation/scripts/check-foundation.sh"]
require(sys.argv[3] == "0" and container["State"]["ExitCode"] == 0, "clean run exit status")
require("foundation contract passed" in (work / "clean.log").read_text().splitlines(),
        "validator success diagnostic")
require(re.search(r"^Python 3\.12(?:\.|$)", (work / "python-version.log").read_text().strip()) is not None,
        "Python 3.12 runtime version")
require(set(services) == {"foundation-check", "postgres", "kafka", "backend", "ingress"},
        "rendered Compose services")
require(container["Image"] == image["Id"], "container uses the freshly built image")
require(image["Config"]["Entrypoint"] == entrypoint, "image entrypoint")
require([container["Path"], *container["Args"]] == entrypoint, "container invocation")

image_user = image["Config"]["User"]
require(re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", image_user), "numeric non-root UID and GID")
require(container["Config"]["User"] == image_user, "container uses the image user")

base = re.findall(r"^FROM\s+(\S+)", Path(sys.argv[2]).read_text(), re.MULTILINE)[-1]
name, _, digest = base.partition("@")
require(name == "python:3.12-alpine", "approved Python runtime base")
require(digest == "sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89",
        "approved Python runtime base digest")
labels = image["Config"]["Labels"]
require(labels.get("org.opencontainers.image.base.name") == name, "image base name label")
require(labels.get("org.opencontainers.image.base.digest") == digest, "image base digest label")
print(f"Runtime base {base}, user {image_user}, entrypoint {entrypoint}")

host = container["HostConfig"]
require(host["ReadonlyRootfs"], "read-only root filesystem")
require(bool({"no-new-privileges", "no-new-privileges:true", "no-new-privileges=true"}
             .intersection(host["SecurityOpt"] or [])), "no-new-privileges")
require(set(host["CapDrop"] or []) == {"ALL"} and not host["CapAdd"], "Linux capabilities")
require(not host["Privileged"], "privileged mode")
require(host["NetworkMode"] == "none", "network mode")
require(not host["PublishAllPorts"] and not host["PortBindings"] and
        not any((container["NetworkSettings"]["Ports"] or {}).values()), "published ports")
require(not host["Binds"] and not host.get("Mounts") and not host["VolumesFrom"] and
        not container["Mounts"], "mounts, including Docker socket")
print("Runtime isolation verified: read-only root, no-new-privileges, all capabilities dropped, "
      "network none, no published ports or mounts")
PY
record_pass 'FH-01 clean Compose entrypoint'
record_pass 'FH-07 built image and container isolation'

# Copy the contract inputs into a private fixture so the probe can never export
# checkout secrets even if the build-context exclusions regress.
fixture="$work/fixture"
inputs=(
    .dockerignore .env.example Makefile compose.yml
    backend/pyproject.toml backend/requirements/{base,build,dev}.{in,txt}
    frontend/package.json frontend/package-lock.json
    infrastructure/README.md "$dockerfile" infrastructure/foundation/scripts/check-foundation.sh
    scripts/check-foundation.sh scripts/foundation-contract.py
)
if [[ -f "$root/$dockerfile.dockerignore" ]]; then
    inputs+=("$dockerfile.dockerignore")
fi
for path in "${inputs[@]}"; do
    mkdir -p "$fixture/$(dirname "$path")"
    cp -- "$root/$path" "$fixture/$path"
done

canaries=(.env private.key .git/config codex-debug/trace.txt unrelated.txt)
for path in "${canaries[@]}"; do
    mkdir -p "$fixture/$(dirname "$path")"
    printf 'synthetic context canary\n' > "$fixture/$path"
done

# Use the production Dockerfile's relative location so a Dockerfile-specific
# ignore file would apply to this export exactly as it does to the real build.
printf 'FROM scratch\nCOPY . /\n' > "$fixture/$dockerfile"
write_override "$work/context.yml" "$context_image"
context_compose=(compose --env-file "$fixture/.env.example" -p "$context_project"
    -f "$fixture/compose.yml" -f "$work/context.yml")
docker_step "${context_compose[@]}" build "$service"
images+=("$context_image")
docker_step image inspect --format 'Context image ID {{.Id}}' "$context_image"
context_container="$context_project-check"
# A created container can be exported without running a process in the scratch image.
context_id="$(docker_step container create --name "$context_container" "$context_image" /context-probe)"
containers+=("$context_container")
printf 'Context container ID %s\n' "$context_id"
docker_step container export --output "$work/context.tar" "$context_container"
python3 - "$work/context.tar" "$fixture/.env.example" "${canaries[@]}" <<'PY'
import sys
import tarfile
from pathlib import Path

with tarfile.open(sys.argv[1]) as archive:
    members = {member.name.removeprefix("./"): member for member in archive}
    for canary in sys.argv[3:]:
        if canary in members:
            raise SystemExit(f"Build context leaked canary {canary}")
    env_template = members.get(".env.example")
    if (env_template is None or not env_template.isfile()
            or archive.extractfile(env_template).read() != Path(sys.argv[2]).read_bytes()):
        raise SystemExit("Build context did not export the original environment template")
print(f"Build context excluded {len(sys.argv[3:])} seeded canaries and exported the environment template.")
PY
record_pass 'FH-04 effective build context'

expect_contract_failure() {
    local project="$1" artifact="$2" message="$3"
    local image="$project:smoke" container="$project-check" status=0
    local evidence="$work/$project"
    mkdir "$evidence"
    write_override "$evidence/override.yml" "$image"
    local compose=(compose --env-file "$fixture/.env.example" -p "$project"
        -f "$fixture/compose.yml" -f "$evidence/override.yml")
    docker_step "${compose[@]}" build "$service"
    images+=("$image")
    docker_step image inspect --format '{{.Id}}' "$image" > "$evidence/image.id"

    containers+=("$container")
    docker_step "${compose[@]}" run --no-deps -T --name "$container" "$service" \
        > "$evidence/run.log" 2>&1 || status=$?
    cat "$evidence/run.log"
    docker_step container inspect "$container" > "$evidence/container.json"

    python3 - "$evidence" "$status" "$artifact" "$message" <<'PY'
import json
import sys
from pathlib import Path

evidence = Path(sys.argv[1])
image_id = (evidence / "image.id").read_text().strip()
container, = json.loads((evidence / "container.json").read_text())
status = int(sys.argv[2])
state = container["State"]
print(f"Broken image ID {image_id}")
print(f"Broken container ID {container['Id']}, Compose exit {status}, container exit {state['ExitCode']}")
if (container["Image"] != image_id or state["Status"] != "exited" or state["Error"]
        or status != 1 or state["ExitCode"] != 1):
    raise SystemExit("Broken fixture did not run its built image to the expected process exit")
diagnostic = f"foundation contract failed: {sys.argv[3]}: {sys.argv[4]}"
if not any(line.startswith(diagnostic) for line in (evidence / "run.log").read_text().splitlines()):
    raise SystemExit(f"Broken fixture did not emit {diagnostic!r}")
PY
}

cp -- "$root/$dockerfile" "$fixture/$dockerfile"
printf '{\n' > "$fixture/frontend/package-lock.json"
expect_contract_failure "$broken_project" frontend/package-lock.json "cannot parse input"
record_pass 'FH-05 validator rejects successfully built broken fixture'

cp -- "$root/frontend/package-lock.json" "$fixture/frontend/package-lock.json"
# Omit a file from the snapshot while preserving the original runtime stage and entrypoint.
sed -i '/^COPY /s/ Makefile / /' "$fixture/$dockerfile"
expect_contract_failure "$missing_project" Makefile "missing required foundation file within the snapshot"
record_pass 'FH-02 validator reports a required file omitted from the built snapshot'
