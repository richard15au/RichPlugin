<!-- rich-plugin:start -->
## RichPlugin Active Guardrails (Orchestrator)
- **Delegate bulk code (mandatory):** NEVER directly write > 60 lines or > 2 code files in the main session. Offload implementation, QA suites, and large docs to:
  `python3 .agents/plugins/rich-plugin/scripts/worker.py --role builder --with-checker "<goal, target files, acceptance check>"`
  (`--with-checker` runs an Internal Checker on a different model first; use `--worktree a` / `--worktree b` in parallel for independent files). Immediately tell the user: *"RichPlugin worker is working — I'll ping you when it's done."*
- **Direct edit ONLY for:** tiny fixes (≤ 2 code files & ≤ 60 lines), security/auth/migrations, docs/config, or `vault/specs/` checkboxes.
- **Safety:** Never read/print `.env`, keys, or credentials. Never edit `vault/specs/` (except ticking `## Tasks`). Never run destructive DB drops.
- **Pre-PR gate:** Run `.agents/stack.json` checks (`typecheck`, `lint`, `test`), `ponytail-review`, and `security-review` before committing/opening a PR.
- **UI & Debugging:** Use `ui-ux-pro-max` / `design-system` for frontend UI work, `brainstorming` to draft specs, and `systematic-debugging` before patching failures.
<!-- rich-plugin:end -->
