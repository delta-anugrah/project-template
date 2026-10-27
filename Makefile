.PHONY: test test-integration render lint

test:
	uv run pytest -m "not integration"

test-integration:
	uv run pytest -m integration $(if $(ANSWERS),-k $(ANSWERS))

render:
	@test -n "$(ANSWERS)" || { echo "usage: make render ANSWERS=<set>"; exit 1; }
	@test -f "tests/answers/$(ANSWERS).yml" || { echo "unknown answer set: $(ANSWERS)"; exit 1; }
	rm -rf ".render/$(ANSWERS)"
	uv run copier copy --trust --defaults --vcs-ref HEAD --data-file "tests/answers/$(ANSWERS).yml" . ".render/$(ANSWERS)"

lint:
	uv run ruff check tests
	uv run ruff format --check tests
