# Quality gates for render-as-html. `make check` is THE pre-push answer to
# "does the repo pass?" — CI runs exactly this.
SHELL := /bin/bash
PYTEST := uv run --isolated --with pytest==9.2.0 python -m pytest

.PHONY: sync generated check test test-phone perf tokens versions contracts lint-examples phone browser-tasks

sync:
	node scripts/sync-generated.mjs --write

generated:
	node scripts/sync-generated.mjs

check: generated test perf tokens versions contracts lint-examples
	@echo "make check: all gates green"

test:
	$(PYTEST) tests/ -q

test-phone:
	$(PYTEST) tests/test_phone_check.py -q

perf:
	uv run python scripts/perf_harness.py --check --no-report

tokens:
	node scripts/check-tokens.mjs

versions:
	node scripts/check-versions.mjs

contracts:
	node scripts/review-contracts.mjs
	node scripts/check-contracts.mjs

# Every page under examples/ is a real artifact and faces the full gate, incl.
# the >=3 HTML-native feature floor. Only examples/primitives/*.html — the
# single-primitive reference frames, which showcase one feature in isolation by
# design — lint with --reference, which skips ONLY that floor.
lint-examples:
	node scripts/lint-artifact.mjs index.html examples/*.html references/alternatives.html references/config.html
	node scripts/lint-artifact.mjs --reference examples/primitives/*.html

# Phone-width check of every example (375px: sideways scroll, controls that
# zoom iOS). Needs a local Chrome, so it is not part of `check`/CI.
phone:
	@fail=0; for f in index.html examples/*.html; do node scripts/phone-check.mjs "$$f" || fail=1; done; exit $$fail

BROWSER_TASK_FLAGS ?=
browser-tasks:
	node scripts/browser-tasks.mjs $(BROWSER_TASK_FLAGS)
