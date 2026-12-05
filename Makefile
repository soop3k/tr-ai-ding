.PHONY: check test-foundation test-bdd compose-config

check: scripts/check-foundation.sh
	./scripts/check-foundation.sh

test-foundation:
	./tests/foundation/test_foundation.sh

test-bdd:
	bash tests/runtime/test_runtime.sh

compose-config:
	docker compose config --quiet
