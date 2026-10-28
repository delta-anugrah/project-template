---
name: regen-api-docs
description: Regenerates the template's committed packages/contracts/openapi.json.jinja and the Postman collection .jinja from a fresh render. Use after changing any api route, contract schema, swagger option or the gen-openapi / gen-postman scripts under template/, or when test_openapi_committed_and_current or make check-api-docs fails in a render.
---

# Regenerate the template's API docs

The template ships `openapi.json` and the Postman collection as `.jinja` files that must equal the generator output byte for byte in every api render. Only the project slug differs between renders.

1. Stage your template changes (`git add -A`): `make render` copies from `HEAD` plus the dirty tree.
2. Render and generate:

   ```bash
   make render ANSWERS=full
   cd .render/full && git init -qb dev && make setup && make api-docs && cd ../..
   ```

3. Copy the output back, turning the slug into `{{ project_slug }}` and wrapping every other part that holds `{{` in `{% raw %}`:

   ```bash
   python3 - <<'EOF'
   import pathlib
   render, tpl, slug = pathlib.Path(".render/full"), pathlib.Path("template"), "demo-shop"
   def raw(text):
       parts = text.split(slug)
       return "{{ project_slug }}".join(f"{{% raw %}}{p}{{% endraw %}}" if "{{" in p or "{%" in p else p for p in parts)
   pairs = {
       "packages/contracts/openapi.json": "packages/{% if 'api' in components %}contracts{% endif %}/openapi.json.jinja",
       f"postman/collections/{slug}.postman_collection.json": "{% if 'api' in components %}postman{% endif %}/collections/{{ project_slug }}.postman_collection.json.jinja",
   }
   for src, dst in pairs.items():
       (tpl / dst).write_text(raw((render / src).read_text()))
   EOF
   ```

4. Check: `uv run pytest tests/test_api_contract.py`, then `make test-integration ANSWERS=full` (it runs `make ci`, which includes `check-api-docs`).
