.PHONY: test test-integration render lint

ANSWER_SETS := $(sort $(basename $(notdir $(wildcard tests/answers/*.yml))))
empty :=
space := $(empty) $(empty)
# ANSWERS=other selects the integration tests that no answer set selects.
OTHER_FILTER := not ($(subst $(space), or ,$(ANSWER_SETS)))

test:
	uv run pytest -n auto -m "not integration"

test-integration:
	uv run pytest -m integration $(if $(ANSWERS),-k "$(if $(filter other,$(ANSWERS)),$(OTHER_FILTER),$(ANSWERS))")

render:
	@test -n "$(ANSWERS)" || { echo "usage: make render ANSWERS=<set>"; exit 1; }
	@test -f "tests/answers/$(ANSWERS).yml" || { echo "unknown answer set: $(ANSWERS)"; exit 1; }
	rm -rf ".render/$(ANSWERS)"
	uv run copier copy --trust --defaults --vcs-ref HEAD --data-file "tests/answers/$(ANSWERS).yml" . ".render/$(ANSWERS)"

lint:
	uv run ruff check tests
	uv run ruff format --check tests
