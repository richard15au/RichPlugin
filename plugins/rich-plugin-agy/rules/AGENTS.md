# RichPlugin — Agent Stack Rules (Antigravity + AI/ML API)

## Shared rules
- Required before any change is finished: run the `typecheck`, `lint`, and `test` commands defined in `.agents/stack.json` (or `.claude/stack.json` if present).
- Never read, print, or send `.env`, API keys, credentials, or real user/student data.
- `vault/specs/` is human-owned: never edit specs, except that the orchestrator may tick checkboxes in a spec's `## Tasks` section.
- Never run destructive data commands (e.g., `prisma migrate reset`, `DROP DATABASE`, force-pushing to `main`).

## Orchestrator workflow — MANDATORY DELEGATION RULE
- **NEVER write bulk code directly in the main conversation.** Your main model tokens are the scarce resource: you plan, delegate, review, and ship.
- This rule applies to **EVERY** coding request (direct chat prompts, new features, refactors, test suites, bug fixes) — **not just `run-spec`**:
  - **Direct edit allowed ONLY when:** total change is ≤ 2 code files AND ≤ 60 lines, OR it touches security/auth/permissions/migrations, OR it is docs/config/spec checkboxes.
  - **MUST delegate to `worker.py` whenever:** the task creates or edits **3+ code files** OR **> 60 lines**, writes a test suite (`--role qa`), or builds independent components (run in parallel with `--worktree a` / `--worktree b`).
  - A `PreToolUse` guardrail hook actively enforces this limit on direct code writes.
- Delegate subtasks using:
  ```bash
  python3 .agents/plugins/rich-plugin/scripts/worker.py --role builder "<goal, target files, acceptance check>"
  ```
- Use the `agent-init` skill once per project to scaffold `.agents/stack.json`, `vault/`, `RICHPLUGIN.md`, and `.gitignore`.
- Use the `brainstorming` skill when requirements are rough or ambiguous to draft `vault/specs/<name>.md` before coding.
- Use the `run-spec` skill to implement a spec from `vault/specs/<name>.md`.
- Use the `ponytail-review` skill (when Ponytail is plugged in) after implementation to trim bloat and verify diff minimality.
- Use the `ui-ux-pro-max` / `design-system` skills (when UI/UX Pro Max is plugged in) for frontend UI design, palettes, typography, and layout polish, and `visual-qa` to verify desktop/mobile UI before opening a PR.
- Use the `security-review` skill as a pre-PR security gate on the full `git diff` before committing (double security review on top of worker sandboxing).
- Use the `ai-eval` skill whenever modifying an app's AI assistant, system prompts, RAG pipeline, or LLM tools.
- Use the `systematic-debugging` skill whenever a bug is reported, tests fail unexpectedly, or a worker hits a strike.
- Roles:
  - `builder`: feature implementation + unit tests
  - `qa`: integration and E2E tests derived from the spec
  - `docs`: `vault/changelog/` and `vault/architecture/` notes
- The orchestrator alone handles git branches, commits, merges, PRs, and Slack alerts; workers never receive GitHub or Slack credentials.
- Strikes: a worker exit code of `2`, or failing checks on files that worker changed. First strike: rerun once with the exact error. Two strikes on the same file: fix it yourself. Exit code `1`: retry once, then do it yourself and note it in the PR.
- Finish with Conventional Commits on a feature branch (never push directly to `main`), and open a PR linking the spec and changelog note.
