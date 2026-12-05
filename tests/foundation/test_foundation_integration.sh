#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fixtures="${repo_root}/tests/foundation/fixtures"
workspace="$(mktemp -d)"
probe_image=
probe_container=
cleanup() {
  local status=$?
  if [[ -n "${probe_container}" ]] && ! docker container rm "${probe_container}" >/dev/null; then
    status=1
  fi
  if [[ -n "${probe_image}" ]] && ! docker image rm "${probe_image}" >/dev/null; then
    status=1
  fi
  rm -r -- "${workspace}"
  exit "${status}"
}
trap cleanup EXIT

dockerfile=infrastructure/foundation/Dockerfile
required_inputs=(
  .env.example .dockerignore compose.yml Makefile infrastructure/README.md
  "${dockerfile}" infrastructure/foundation/scripts/check-foundation.sh
  backend/pyproject.toml backend/requirements/{base,dev,build}.{in,txt}
  frontend/{package.json,package-lock.json} scripts/{check-foundation.sh,foundation-contract.py}
)
baseline="${workspace}/baseline"
for path in "${required_inputs[@]}"; do
  mkdir -p "${baseline}/$(dirname "${path}")"
  cp "${repo_root}/${path}" "${baseline}/${path}"
done
if [[ -f "${repo_root}/${dockerfile}.dockerignore" ]]; then
  cp "${repo_root}/${dockerfile}.dockerignore" "${baseline}/${dockerfile}.dockerignore"
fi

passed=0
failed=0
expect() {
  local scenario="$1" expected_status="$2" diagnostic="$3" output status
  shift 3
  if output="$("$@" 2>&1)"; then
    status=0
  else
    status=$?
  fi
  if [[ "${status}" == "${expected_status}" && "${output}" == *${diagnostic}* ]]; then
    printf 'PASS %s\n' "${scenario}"
    passed=$((passed + 1))
  else
    printf 'FAIL %s (expected exit %s%s, got exit %s)\n%s\n' \
      "${scenario}" "${expected_status}" "${diagnostic:+ and diagnostic matching ${diagnostic}}" \
      "${status}" "${output}" >&2
    failed=$((failed + 1))
  fi
}

fresh_fixture() {
  fixture="$(mktemp -d "${workspace}/case.XXXXXX")"
  cp -R "${baseline}/." "${fixture}/"
}

host_check() {
  bash "$1/scripts/check-foundation.sh"
}

expect "FH-01 complete checkout passes the host entrypoint" 0 \
  "A0 foundation checks passed" host_check "${baseline}"

for path in "${required_inputs[@]}"; do
  fresh_fixture
  rm -- "${fixture}/${path}"
  diagnostic="foundation contract failed: ${path}:"
  if [[ "${path}" == backend/requirements/build.in || "${path}" == backend/requirements/build.txt ]]; then
    diagnostic="foundation contract failed: backend/requirements/build.txt: expected the build backend lock pair"
  fi
  if [[ "${path}" == scripts/check-foundation.sh ]]; then
    # Invoke the public validator directly when the launcher itself is absent.
    expect "FH-02 missing ${path}" 1 "${diagnostic}" \
      python3 "${baseline}/scripts/foundation-contract.py" --root "${fixture}"
  else
    expect "FH-02 missing ${path}" 1 "${diagnostic}" \
      host_check "${fixture}"
  fi
done

fresh_fixture
python3 "${fixtures}/mutate_foundation.py" "${fixture}" compose comment
expect "FH-03 ports in a Compose comment are accepted" 0 \
  "A0 foundation checks passed" host_check "${fixture}"

while IFS='|' read -r scenario diagnostic; do
  fresh_fixture
  python3 "${fixtures}/mutate_foundation.py" "${fixture}" compose "${scenario}"
  expect "FH-03 ${scenario}" 1 "foundation contract failed: compose.yml: ${diagnostic}" \
    host_check "${fixture}"
done <<'POLICIES'
extra-service|expected exactly the approved A1 services
mutable-external-image|external runtime images must use an immutable digest
published-port|ports is forbidden
socket-mount|volumes is forbidden
writable-root|read_only must be enabled
missing-no-new-privileges|security_opt must enable no-new-privileges
added-capability|cap_add is forbidden
relaxed-cap-drop|cap_drop must include ALL
POLICIES

while IFS='|' read -r scenario artifact diagnostic; do
  fresh_fixture
  python3 "${fixtures}/mutate_foundation.py" "${fixture}" lock "${scenario}"
  expect "FH-06 ${scenario}" 1 "foundation contract failed: ${artifact}: ${diagnostic}" \
    host_check "${fixture}"
done <<'LOCKS'
python-pin|backend/requirements/base.txt|expected locked direct pin
python-hash|backend/requirements/base.txt|*requires valid SHA-256 hash records
python-include|backend/requirements/dev.txt|expected exactly one include of base.txt
npm-root|frontend/package-lock.json|root dependencies disagree
npm-integrity|frontend/package-lock.json|node_modules/*requires valid npm integrity
LOCKS

fresh_fixture
sed -i 's#^FROM python:3.12-alpine@sha256:[^ ]*$#FROM python:3.12-alpine#' \
  "${fixture}/${dockerfile}"
expect "FH-06 unapproved Python runtime base" 1 \
  "foundation contract failed: ${dockerfile}: expected the final runtime stage to use python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89" \
  host_check "${fixture}"

export_build_context() {
  local image="traiding-foundation-context-probe:${workspace##*.}"
  if ! docker build --quiet --tag "${image}" --file "${fixture}/${dockerfile}" "${fixture}"; then
    return 1
  fi
  probe_image="${image}"
  probe_container="$(docker container create "${probe_image}")" || return 1
  docker container export --output "${workspace}/context.tar" "${probe_container}" || return 1
  tar -tf "${workspace}/context.tar" > "${workspace}/context-files" || return 1
}

contains_context_path() {
  grep -Fxq -e "context/$1" -e "./context/$1" "${workspace}/context-files"
}

fresh_fixture
# Use the production Dockerfile pathname so any Dockerfile-specific ignore file applies.
cp "${fixtures}/Context.Dockerfile" "${fixture}/${dockerfile}"
canaries=(.env foundation-canary.pem .git/config codex-debug/context-canary.txt
          unrelated-context-canary.txt frontend/context-canary.txt)
for path in "${canaries[@]}"; do
  mkdir -p "${fixture}/$(dirname "${path}")"
  printf 'H06 harmless context canary\n' > "${fixture}/${path}"
done

# Keep Docker cleanup state in this shell and only check entries after a real export.
if export_build_context > "${workspace}/context-probe.log" 2>&1; then
  expect "FH-04 context export includes the allowed Makefile control" 0 "" \
    contains_context_path Makefile
  for path in "${canaries[@]}"; do
    expect "FH-04 context excludes ${path}" 1 "" contains_context_path "${path}"
  done
else
  printf 'FAIL FH-04 could not export the filtered Docker build context\n' >&2
  cat "${workspace}/context-probe.log" >&2
  failed=$((failed + 1))
fi

printf '%s foundation integration scenarios passed, %s failed\n' "${passed}" "${failed}"
if (( failed != 0 )); then
  exit 1
fi
