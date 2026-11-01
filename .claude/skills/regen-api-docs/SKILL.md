---
name: regen-api-docs
description: Regenerates the template's committed packages/contracts/openapi.json.jinja, the generated api-types.gen.ts and the Postman v3 collection folder from a fresh render. Use after changing any api route, contract schema, swagger option or the gen-openapi / gen-postman scripts under template/, or when test_openapi_committed_and_current or make check-api-docs fails in a render.
disable-model-invocation: true
---

# Regenerate the template's API docs

The template ships `openapi.json` as a `.jinja` file, the Postman v3 collection as a plain folder named `{{ project_slug }}` and `api-types.gen.ts` as a plain file. All three must equal the generator output byte for byte in every api render. Only the project slug differs between renders: it is the OpenAPI title and the collection folder name. The collection files and the types file never contain it. `postman/environments/` is hand-written and user-owned, so leave it alone here.

1. Stage your template changes (`git add -A`): `make render` copies from `HEAD` plus the dirty tree.
2. Render and generate:

   ```bash
   make render ANSWERS=full
   cd .render/full && git init -qb dev && make setup && make api-docs && cd ../..
   ```

3. Copy the output back:

   ```bash
   python3 - <<'EOF'
   import pathlib, shutil
   render, tpl, slug = pathlib.Path(".render/full"), pathlib.Path("template"), "demo-shop"
   openapi = (render / "packages/contracts/openapi.json").read_text()
   assert "{{" not in openapi and "{%" not in openapi
   (tpl / "packages/{% if 'api' in components %}contracts{% endif %}/openapi.json.jinja").write_text(
       openapi.replace(f'"{slug}"', '"{{ project_slug }}"')
   )
   types = "packages/contracts/src/api-types.gen.ts"
   assert slug not in (render / types).read_text()
   shutil.copyfile(render / types, tpl / "packages/{% if 'api' in components %}contracts{% endif %}/src/api-types.gen.ts")
   target = tpl / "{% if 'api' in components %}postman{% endif %}/collections/{{ project_slug }}"
   shutil.rmtree(target, ignore_errors=True)
   shutil.copytree(render / "postman/collections" / slug, target)
   EOF
   ```

4. Check: `uv run pytest tests/test_api_contract.py`, then `make test-integration ANSWERS=full` (it runs `make ci`, which includes `check-api-docs`).
