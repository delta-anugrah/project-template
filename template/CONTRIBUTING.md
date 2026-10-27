<!-- managed by project-template: change it upstream -->

# Contributing

## Set up

1. Run `make doctor` and fix what it reports.
2. Run `make setup` to install dependencies.
3. Run `make check` before every PR. It runs formatting, lint, types, tests, duplication, docs, comment and workflow policy checks. CI also runs `make lint-workflows` (needs Docker).

Run `make configure` to change the project answers (domains, deploy target and the rest) when they change. Run `make help` to see every target.

## Branches and commits

- Open PRs into `dev`. Name branches `<type>/<kebab>`.
- Write commits as Conventional Commits in English: `type(scope): summary`.
- Never add AI attribution to commits or PR bodies. A hook and CI both reject it.

## Pull requests

- Fill in every section of the PR template in `.github/pull_request_template.md`: replace each placeholder and fill the Verification Result column. The PR title is at most 72 characters.
- Keep docs in step with code. `docs/DOCS-MAP.md` lists which docs each code area affects.
- Follow the rules in `docs/CODING-STANDARD.md` and the review steps in `docs/REVIEW-CHECKLIST.md`.
- A decision with lasting impact gets an ADR. See `docs/adr/README.md`.

## Workflows and hooks

The workflows under `.github` and the hooks in `.husky` are owned by project-template. Change them upstream, not here.
