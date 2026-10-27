# Docs map

Maps each code area to the docs it affects (MAINT-7). A PR that touches an area must also touch one of its docs, or say `- Docs: not needed: <reason>` in the PR body. A doc entry ending in `/` means any file under that folder. Add a row for every new area.

| Code area (glob)       | Docs to update                         |
| ---------------------- | -------------------------------------- |
| `Makefile`             | `README.md`, `CONTRIBUTING.md`         |
| `.env.example`         | `README.md`                            |
| `.github/workflows/**` | `CONTRIBUTING.md`                      |
| `.husky/**`            | `CONTRIBUTING.md`                      |
| `.claude/**`           | `.claude/README.md`, `CLAUDE.md`       |
| `scripts/**`           | `CONTRIBUTING.md`                      |
| `packages/core/**`     | `docs/CODING-STANDARD.md`, `README.md` |
