.PHONY: test demo check

test:
	@python3 -m pytest

demo:
	@python3 -m faultline demo --json reports/demo.json --md reports/demo.md

check: test demo
