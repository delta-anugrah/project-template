# managed by project-template: change it upstream

.PHONY: check-renovate

RENOVATE = renovate/renovate:44.169.0@sha256:99c305024372fe8fc928a187dccfa276ebfd3e6911b967cb7b8667376ed6c046

# The image's entrypoint runs renovate itself, so the validator is named as the entrypoint.
check-renovate: ## Validate renovate.json with the renovate-config-validator (needs Docker)
	docker run --rm --entrypoint renovate-config-validator -v "$(CURDIR)":/repo -w /repo $(RENOVATE) --strict renovate.json
