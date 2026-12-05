#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
workspace="$(mktemp -d)"
trap 'rm -rf -- "${workspace}"' EXIT

baseline="${workspace}/baseline"
mkdir -p "${baseline}"/{backend/requirements,frontend,infrastructure/foundation/scripts,scripts}
cp "${repo_root}/scripts/"{check-foundation.sh,foundation-contract.py} "${baseline}/scripts/"

printf '%s\n' 'CHECK_SERVICE_IMAGE=traiding-foundation:0.1.0' > "${baseline}/.env.example"
cp "${repo_root}/.dockerignore" "${baseline}/.dockerignore"
printf '%s\n' 'check:' > "${baseline}/Makefile"
printf '%s\n' '# Infrastructure' > "${baseline}/infrastructure/README.md"
dockerfile="infrastructure/foundation/Dockerfile"
printf '%s\n' 'FROM scratch AS snapshot' \
  'FROM python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89 AS runtime' \
  'ENTRYPOINT ["/bin/sh", "/contract/infrastructure/foundation/scripts/check-foundation.sh"]' \
  > "${baseline}/${dockerfile}"
entrypoint="infrastructure/foundation/scripts/check-foundation.sh"
cp "${repo_root}/${entrypoint}" "${baseline}/${entrypoint}"

cat > "${baseline}/compose.yml" <<'YAML'
# ports: ['9000:9000']
name: traiding-foundation
services:
  postgres:
    image: postgres:16.6-alpine@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  kafka:
    image: apache/kafka:3.9.0@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  backend:
    image: traiding-backend:0.1.0@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  ingress:
    image: nginx:1.27.3-alpine@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  foundation-check:
    build:
      context: .
      dockerfile: infrastructure/foundation/Dockerfile
    image: ${CHECK_SERVICE_IMAGE}
    labels:
      fixture.note: 'Example: ports: and /var/run/docker.sock'
    read_only: true
    security_opt: [no-new-privileges:true]
    cap_drop: [ALL]
    network_mode: none
    user: '10001:10001'
YAML

cat > "${baseline}/backend/pyproject.toml" <<'TOML'
[build-system]
requires = ["setuptools==84.2.1"]
build-backend = "setuptools.build_meta"

[project]
dependencies = ["Demo_Pkg==1.2.3"]
TOML
printf '%s\n' 'demo-pkg==1.2.3' > "${baseline}/backend/requirements/base.in"
printf '%s\n' '-r base.in' 'test-tool==2.0' > "${baseline}/backend/requirements/dev.in"
printf 'demo-pkg==1.2.3 \\\n    --hash=sha256:%064d\n' 0 > "${baseline}/backend/requirements/base.txt"
printf '%s\n' '-r base.txt' > "${baseline}/backend/requirements/dev.txt"
printf 'test-tool==2.0 --hash=sha256:%064d\n' 1 >> "${baseline}/backend/requirements/dev.txt"
printf '%s\n' 'setuptools==84.2.1' > "${baseline}/backend/requirements/build.in"
printf 'setuptools==84.2.1 --hash=sha256:%064d\n' 2 > "${baseline}/backend/requirements/build.txt"

cat > "${baseline}/frontend/package.json" <<'JSON'
{"name":"fixture","version":"1.0.0","dependencies":{"react":"19.0.0","react-dom":"19.0.0"}}
JSON
cat > "${baseline}/frontend/package-lock.json" <<'JSON'
{
  "name":"fixture",
  "version":"1.0.0",
  "lockfileVersion":3,
  "packages":{
    "":{"name":"fixture","version":"1.0.0","dependencies":{"react":"19.0.0","react-dom":"19.0.0"}},
    "node_modules/react":{
      "version":"19.0.0",
      "resolved":"https://registry.npmjs.org/react/-/react-19.0.0.tgz",
      "integrity":"sha512-WtKdFM7ls47zkKHFVzMz8opM7LkcsIp9amDUBIAWirg70RM71WRSjdILPsY5Uv1D42ZpUfaPILDlfactHgsRkw=="
    },
    "node_modules/react-dom":{
      "version": "19.0.0",
      "dependencies":{"scheduler":"^0.25.0"},
      "integrity":"sha512-WtKdFM7ls47zkKHFVzMz8opM7LkcsIp9amDUBIAWirg70RM71WRSjdILPsY5Uv1D42ZpUfaPILDlfactHgsRkw=="
    },
    "node_modules/scheduler":{
      "version":"0.25.0",
      "integrity":"sha512-WtKdFM7ls47zkKHFVzMz8opM7LkcsIp9amDUBIAWirg70RM71WRSjdILPsY5Uv1D42ZpUfaPILDlfactHgsRkw=="
    }
  }
}
JSON

passed=0
failed=0
expect() {
  local scenario="$1" expected_status="$2" expected_output="$3"
  shift 3
  local output status
  if output="$("$@" 2>&1)"; then
    status=0
  else
    status=$?
  fi
  if [[ "${status}" == "${expected_status}" && "${output}" == *"${expected_output}"* ]]; then
    printf 'PASS %s\n' "${scenario}"
    passed=$((passed + 1))
  else
    printf 'FAIL %s (expected exit %s and %s, got exit %s)\n%s\n' \
      "${scenario}" "${expected_status}" "${expected_output}" "${status}" "${output}" >&2
    failed=$((failed + 1))
  fi
}

fresh_fixture() {
  fixture="$(mktemp -d "${workspace}/case.XXXXXX")"
  cp -R "${baseline}/." "${fixture}/"
}

offline_check() {
  local root="$1"
  # Invoke the real CLI against a separate snapshot, including when a copy is missing.
  python3 "${repo_root}/scripts/foundation-contract.py" --root "${root}"
}

host_check() {
  bash "$1/scripts/check-foundation.sh"
}

expect "complete offline scaffold" 0 "foundation contract passed" offline_check "${baseline}"
expect "safe Compose with ports and socket examples in comments or labels" 0 \
  "A0 foundation checks passed" host_check "${baseline}"

fresh_fixture
: > "${fixture}/${entrypoint}"
expect "empty copied container entrypoint" 1 \
  "${entrypoint}: expected to run the foundation validator" host_check "${fixture}"

fresh_fixture
printf '%s\n' '#!/bin/sh' 'exit 0' > "${fixture}/${entrypoint}"
expect "copied container entrypoint exits successfully without running the validator" 1 \
  "${entrypoint}: expected to run the foundation validator" host_check "${fixture}"

fresh_fixture
: > "${fixture}/${dockerfile}"
expect "empty Dockerfile" 1 "${dockerfile}: expected the final runtime stage to run" \
  host_check "${fixture}"

fresh_fixture
sed -i 's#^FROM python:3.12-alpine@sha256:[^ ]* AS runtime$#FROM python:3.12-alpine AS runtime#' \
  "${fixture}/${dockerfile}"
expect "unapproved Python runtime base" 1 \
  "${dockerfile}: expected the final runtime stage to use python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89" \
  host_check "${fixture}"

fresh_fixture
printf '%s\n' 'ENTRYPOINT ["/bin/sh", "-c", "exit 0"]' >> "${fixture}/${dockerfile}"
expect "Dockerfile overrides the runtime entrypoint with a no-op" 1 \
  "${dockerfile}: expected the final runtime stage to run" host_check "${fixture}"

fresh_fixture
printf '%s\n' 'FROM scratch AS later' >> "${fixture}/${dockerfile}"
expect "Dockerfile entrypoint only appears in an earlier build stage" 1 \
  "${dockerfile}: expected the final runtime stage to run" host_check "${fixture}"

for artifact in \
  .env.example .dockerignore compose.yml Makefile infrastructure/README.md \
  infrastructure/foundation/Dockerfile infrastructure/foundation/scripts/check-foundation.sh \
  backend/pyproject.toml backend/requirements/{base,dev}.{in,txt} \
  frontend/{package.json,package-lock.json} scripts/{check-foundation.sh,foundation-contract.py}; do
  fresh_fixture
  rm -- "${fixture}/${artifact}"
  expect "missing ${artifact}" 1 "${artifact}" offline_check "${fixture}"
done

fresh_fixture
printf '%s\n' '# CHECK_SERVICE_IMAGE=example' > "${fixture}/.env.example"
expect "missing environment assignment" 1 ".env.example" offline_check "${fixture}"

fresh_fixture
: > "${fixture}/.dockerignore"
expect "empty build-context policy" 1 "foundation contract failed: .dockerignore:" \
  offline_check "${fixture}"

fresh_fixture
printf '%s\n' '!frontend/**' >> "${fixture}/.dockerignore"
expect "broad build-context exception" 1 "foundation contract failed: .dockerignore:" \
  offline_check "${fixture}"

fresh_fixture
sed -i '/^!Makefile$/d' "${fixture}/.dockerignore"
expect "build-context policy omits required file" 1 "foundation contract failed: .dockerignore:" \
  offline_check "${fixture}"

fresh_fixture
sed -i 's/Demo_Pkg==1.2.3/Demo_Pkg==1.2.4/' "${fixture}/backend/pyproject.toml"
expect "Python project pin drift" 1 "backend/requirements/base.in" offline_check "${fixture}"

fresh_fixture
sed -i 's/Demo_Pkg==/Demo_Pkg[argon2]==/' "${fixture}/backend/pyproject.toml"
expect "Python project extras rejected" 1 "backend/pyproject.toml: extras are unsupported" \
  offline_check "${fixture}"

fresh_fixture
sed -i '/\[build-system\]/,/^$/d' "${fixture}/backend/pyproject.toml"
expect "missing Python build backend evidence" 1 \
  "backend/pyproject.toml: expected setuptools==84.2.1 build backend" offline_check "${fixture}"

fresh_fixture
sed -i 's/setuptools==84.2.1/setuptools==84.2.0/' "${fixture}/backend/pyproject.toml"
expect "inconsistent Python build backend pin" 1 \
  "backend/pyproject.toml: expected setuptools==84.2.1 build backend" offline_check "${fixture}"

fresh_fixture
sed -i 's/setuptools.build_meta/setuptools.build_meta:__legacy__/' "${fixture}/backend/pyproject.toml"
expect "inconsistent Python build backend implementation" 1 \
  "backend/pyproject.toml: expected setuptools==84.2.1 build backend" offline_check "${fixture}"

fresh_fixture
rm -- "${fixture}/backend/requirements/build.txt"
expect "missing Python build backend lock" 1 \
  "backend/requirements/build.txt: expected the build backend lock pair" offline_check "${fixture}"

fresh_fixture
rm -- "${fixture}/backend/requirements/build.in"
expect "missing Python build backend input lock" 1 \
  "backend/requirements/build.txt: expected the build backend lock pair" offline_check "${fixture}"

fresh_fixture
sed -i 's/setuptools==84.2.1/setuptools==84.2.0/' "${fixture}/backend/requirements/build.in"
expect "inconsistent Python build backend input lock" 1 \
  "backend/requirements/build.in: expected exactly setuptools==84.2.1" offline_check "${fixture}"

fresh_fixture
sed -i 's/setuptools==84.2.1/setuptools==84.2.0/' "${fixture}/backend/requirements/build.txt"
expect "inconsistent Python build backend output lock" 1 \
  "backend/requirements/build.txt: expected exactly locked setuptools==84.2.1" offline_check "${fixture}"

fresh_fixture
sed -i 's/demo-pkg==1.2.3/demo-pkg==1.2.4/' "${fixture}/backend/requirements/base.txt"
expect "Python base lock pin drift" 1 "backend/requirements/base.txt" offline_check "${fixture}"

fresh_fixture
sed -i 's/test-tool==2.0/test-tool==2.1/' "${fixture}/backend/requirements/dev.txt"
expect "Python dev lock pin drift" 1 "backend/requirements/dev.txt" offline_check "${fixture}"

while IFS='|' read -r lock direct dependency; do
  fresh_fixture
  cp "${repo_root}/backend/pyproject.toml" "${fixture}/backend/"
  cp "${repo_root}/backend/requirements/"{base,dev}.{in,txt} "${fixture}/backend/requirements/"
  sed -i "/^${dependency}==/,/^[[:space:]]*--hash=sha256:[[:xdigit:]]\{64\}$/d" \
    "${fixture}/backend/requirements/${lock}"
  expect "missing Python dependency ${dependency} required by ${direct}" 1 \
    "backend/requirements/${lock}: ${direct} requires a locked dependency ${dependency}" \
    offline_check "${fixture}"
done <<'TRANSITIVE_PINS'
base.txt|django|asgiref
dev.txt|pytest|pluggy
TRANSITIVE_PINS

fresh_fixture
sed -i 's/test-tool==2.0/test-tool==latest/' "${fixture}/backend/requirements/dev.in"
expect "unpinned Python requirement" 1 "backend/requirements/dev.in" offline_check "${fixture}"

fresh_fixture
sed -i 's/test-tool==2.0/test-tool==2.0 ; python_version < "3" /' \
  "${fixture}/backend/requirements/dev.txt"
expect "conditional Python lock does not satisfy unconditional direct pin" 1 \
  "backend/requirements/dev.txt" offline_check "${fixture}"

fresh_fixture
sed -i '/^-r /d' "${fixture}/backend/requirements/dev.in"
expect "lost Python dev input include" 1 "backend/requirements/dev.in" offline_check "${fixture}"

fresh_fixture
sed -i 's/-r base.txt/-r ..\/base.txt/' "${fixture}/backend/requirements/dev.txt"
expect "invalid Python dev lock include" 1 "backend/requirements/dev.txt" offline_check "${fixture}"

fresh_fixture
sed -i 's/ --hash=.*//' "${fixture}/backend/requirements/dev.txt"
expect "absent Python hash" 1 "backend/requirements/dev.txt" offline_check "${fixture}"

fresh_fixture
sed -i 's/--hash=sha256:.*/--hash=sha256:0123/' "${fixture}/backend/requirements/base.txt"
expect "malformed Python hash" 1 "backend/requirements/base.txt" offline_check "${fixture}"

fresh_fixture
sed -i 's/"react":"19.0.0"/"react":"19.0.1"/' "${fixture}/frontend/package.json"
expect "npm lock root drift" 1 "frontend/package-lock.json" offline_check "${fixture}"

fresh_fixture
sed -i 's/"version":"19.0.0"/"version":"19.0.1"/' "${fixture}/frontend/package-lock.json"
expect "npm direct package resolution drift" 1 "frontend/package-lock.json" offline_check "${fixture}"

fresh_fixture
python3 - "${fixture}/frontend/package-lock.json" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
lock = json.loads(path.read_text())
del lock["packages"]["node_modules/scheduler"]
path.write_text(json.dumps(lock))
PY
expect "missing npm dependency required by react-dom" 1 \
  "frontend/package-lock.json: node_modules/react-dom requires a locked dependency scheduler" \
  offline_check "${fixture}"

while IFS=$'\t' read -r scenario range version status; do
  fresh_fixture
  sed -i "s/\^0\.25\.0/${range}/; s/\"version\":\"0\.25\.0\"/\"version\":\"${version}\"/" \
    "${fixture}/frontend/package-lock.json"
  diagnostic="foundation contract passed"
  if [[ "${status}" == 1 ]]; then
    diagnostic="frontend/package-lock.json: node_modules/react-dom requires scheduler@${range}"
  fi
  expect "${scenario}" "${status}" "${diagnostic}" offline_check "${fixture}"
done <<'SEMVER'
scheduler outside react-dom's zero-major caret range	^0.25.0	0.26.0	1
scheduler within react-dom's zero-major caret range	^0.25.0	0.25.9	0
caret range for a zero major and minor	^0.0.4	0.0.5	1
tilde range stops at the next minor	~0.25.0	0.26.0	1
comparator intersection excludes its upper endpoint	>=0.25.0 <0.26.0	0.26.0	1
alternative range accepts its second branch	^0.25.0 || 0.26.x	0.26.3	0
hyphen range includes its upper endpoint	0.24.0 - 0.25.0	0.25.0	0
stable range excludes prereleases	^0.25.0	0.25.1-beta.0	1
explicit prerelease qualifier permits the same release tuple	^0.25.0-beta.2	0.25.0-beta.10	0
exact range ignores build metadata for precedence	0.25.0	0.25.0+build.2	0
SEMVER

fresh_fixture
cp "${repo_root}/frontend/"{package.json,package-lock.json} "${fixture}/frontend/"
python3 - "${fixture}/frontend" <<'PY'
import json
import sys
from pathlib import Path

frontend = Path(sys.argv[1])
manifest_path = frontend / "package.json"
lock_path = frontend / "package-lock.json"
manifest = json.loads(manifest_path.read_text())
lock = json.loads(lock_path.read_text())
manifest["dependencies"]["react"] = "19.0.0"
lock["packages"][""]["dependencies"]["react"] = "19.0.0"
react = lock["packages"]["node_modules/react"]
react["version"] = "19.0.0"
react["resolved"] = "https://registry.npmjs.org/react/-/react-19.0.0.tgz"
react["integrity"] = (
    "sha512-WtKdFM7ls47zkKHFVzMz8opM7LkcsIp9amDUBIAWirg70RM71WRSjdILPsY5Uv1D42ZpUfaPILDlfactHgsRkw=="
)
manifest_path.write_text(json.dumps(manifest))
lock_path.write_text(json.dumps(lock))
PY
expect "React downgrade violates the locked react-dom peer range" 1 \
  "frontend/package-lock.json: node_modules/react-dom requires peer react@^19.3.1 (found '19.0.0')" \
  offline_check "${fixture}"

fresh_fixture
cp "${repo_root}/frontend/"{package.json,package-lock.json} "${fixture}/frontend/"
python3 - "${fixture}/frontend/package-lock.json" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
lock = json.loads(path.read_text())
del lock["packages"]["node_modules/@rollup/rollup-linux-x64-musl"]
path.write_text(json.dumps(lock))
PY
expect "missing npm optional package for the Linux x64 musl foundation" 1 \
  "node_modules/rollup requires a locked dependency @rollup/rollup-linux-x64-musl" \
  offline_check "${fixture}"

fresh_fixture
sed -i '/"resolved"/s/,$//; /"integrity"/d' "${fixture}/frontend/package-lock.json"
expect "absent npm integrity" 1 "frontend/package-lock.json" offline_check "${fixture}"

fresh_fixture
sed -i 's/"sha512-[^"]*"/"sha512-AAAA"/' "${fixture}/frontend/package-lock.json"
expect "malformed npm integrity" 1 "frontend/package-lock.json" offline_check "${fixture}"

fresh_fixture
printf '%s\n' '{' > "${fixture}/frontend/package-lock.json"
expect "invalid npm JSON" 1 "frontend/package-lock.json" offline_check "${fixture}"

fresh_fixture
printf '%s\n' '  unexpected:' '    image: busybox:1' >> "${fixture}/compose.yml"
expect "extra Compose service" 1 "compose.yml: expected exactly the approved A1 services" \
  host_check "${fixture}"

for policy in \
  'ports: ["127.0.0.1:8080:80"]' 'volumes: ["/var/run/docker.sock:/tmp/docker.sock"]' \
  'volumes: ["./:/tmp/checkout:ro"]' 'privileged: true' 'cap_add: [NET_ADMIN]' 'pid: host' \
  'entrypoint: ["/bin/true"]' 'command: ["/bin/true"]' 'entrypoint: []' 'command: []'; do
  fresh_fixture
  printf '    %s\n' "${policy}" >> "${fixture}/compose.yml"
  expect "forbidden Compose ${policy}" 1 "compose.yml: ${policy%%:*}" host_check "${fixture}"
done

for key in read_only security_opt cap_drop network_mode; do
  fresh_fixture
  sed -i "/^    ${key}:/d" "${fixture}/compose.yml"
  expect "missing Compose ${key}" 1 "compose.yml: ${key}" host_check "${fixture}"
done

fresh_fixture
sed -i 's/context: \./context: .\/infrastructure\/foundation/' "${fixture}/compose.yml"
expect "Compose build uses the wrong context" 1 "compose.yml: build" host_check "${fixture}"

fresh_fixture
sed -i '/dockerfile:/a\      target: snapshot' "${fixture}/compose.yml"
expect "Compose build targets the snapshot stage" 1 "compose.yml: build.target" host_check "${fixture}"

fresh_fixture
sed -i '/dockerfile:/a\      target: runtime' "${fixture}/compose.yml"
expect "Compose build explicitly targets the final runtime stage" 0 \
  "foundation Compose policy passed" host_check "${fixture}"

fresh_fixture
printf '%s\n' 'services: [' > "${fixture}/compose.yml"
expect "Compose rendering failure" 1 "compose.yml: Docker Compose rendering failed" host_check "${fixture}"

printf '%s foundation tests passed, %s failed\n' "${passed}" "${failed}"
if (( failed != 0 )); then
  exit 1
fi
