.PHONY: check test-foundation compose-config

check: scripts/check-foundation.sh
	./scripts/check-foundation.sh

test-foundation:
	./tests/foundation/test_foundation.sh

compose-config:
	docker compose config --quiet
