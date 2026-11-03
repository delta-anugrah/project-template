# managed by project-template: change it upstream

.PHONY: check-renovate audit secrets-scan scan-image

OSV_SCANNER = ghcr.io/google/osv-scanner:v2.7.0@sha256:4f3b7e2c64b9d38a5febc5a7e4a3dfef1d1362f726dea7a2ef4762b46469fcd0
RENOVATE = ghcr.io/renovatebot/renovate:44.169.0@sha256:99c305024372fe8fc928a187dccfa276ebfd3e6911b967cb7b8667376ed6c046
GRYPE = anchore/grype:v0.121.0@sha256:621d56d1d68106b787022c81546f7e0a36202a25d1239f0c20195fab8c16f7ea
# One named volume keeps the vulnerability database, so scanning several images downloads it once.
GRYPE_DB_VOLUME = grype-db
# Registry credentials come from the environment and are forwarded by name, so a token never shows in a command line.
GRYPE_AUTH_FLAGS = $(if $(GRYPE_REGISTRY_AUTH_PASSWORD),-e GRYPE_REGISTRY_AUTH_AUTHORITY -e GRYPE_REGISTRY_AUTH_USERNAME -e GRYPE_REGISTRY_AUTH_PASSWORD)

# The image's entrypoint runs renovate itself, so the validator is named as the entrypoint.
check-renovate: ## Validate renovate.json with the renovate-config-validator (needs Docker)
	docker run --rm --entrypoint renovate-config-validator -v "$(CURDIR)":/repo -w /repo $(RENOVATE) --strict renovate.json

# osv-scanner exits 1 on any finding, so the judge decides; an empty report fails the judge too.
audit: ## Fail on a fixable high or critical vulnerability or a license off the allowlist (needs Docker and network)
	docker run --rm -v "$(CURDIR)":/repo:ro -w /repo $(OSV_SCANNER) scan source --lockfile pnpm-lock.yaml --format json --config osv-scanner.toml --licenses --all-packages | node scripts/check-osv.mjs

secrets-scan: ## Scan the commits in RANGE=<a>..<b> for secrets (needs gitleaks)
	@test -n "$(RANGE)" || { echo "usage: make secrets-scan RANGE=<a>..<b>" >&2; exit 1; }
	gitleaks git --log-opts="$(RANGE)" --redact --no-banner

# The Docker socket lets grype read an image make build tagged; a registry:<ref> image needs GRYPE_REGISTRY_AUTH_* in the environment instead; exit code 2 means a high or critical finding with a fix.
scan-image: ## Fail on a fixable high or critical vulnerability in IMAGE=<ref>; .grype.yaml holds the ignores (needs Docker and network)
	@test -n "$(IMAGE)" || { echo "usage: make scan-image IMAGE=<ref>" >&2; exit 1; }
	@test -f .grype.yaml || { echo "make scan-image: .grype.yaml is missing" >&2; exit 1; }
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v $(GRYPE_DB_VOLUME):/cache -e GRYPE_DB_CACHE_DIR=/cache $(GRYPE_AUTH_FLAGS) -v "$(CURDIR)/.grype.yaml":/work/.grype.yaml:ro -w /work $(GRYPE) --config .grype.yaml --only-fixed --fail-on high $(IMAGE)
