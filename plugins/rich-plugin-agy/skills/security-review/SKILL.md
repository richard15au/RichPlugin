---
name: security-review
description: "Pre-PR security review checklist run by the orchestrator on the full diff before committing or opening a PR. Catches secret leaks, auth/permission regressions, injection vectors, and unsafe config changes."
---

# Security Review (Orchestrator Pre-PR Gate)

Run this review on the full `git diff` **before** committing or opening a PR. This acts as a second security layer on top of worker sandboxing and code-level checks.

## Checklist

1. **Secrets & Sensitive Data**
   - Verify no `.env`, API keys, tokens, private keys (`.pem`, `.key`), webhook URLs, passwords, or real user/student data appear in `git diff` or newly tracked files (`git status --short`).
   - Verify secrets are never logged, printed to stdout/stderr, or returned in error messages.

2. **Auth & Access Control**
   - Check that authentication and authorization checks were not weakened, bypassed, or removed on any route, API handler, or server action.
   - Verify object-level ownership / tenant checks on every read, update, or delete.

3. **Input Validation & Injection**
   - Validate untrusted input at trust boundaries (API params, headers, webhooks, file paths, CLI args).
   - Check for SQL injection (use parameterized queries), command injection (avoid `shell=True` / unescaped interpolation), XSS (`dangerouslySetInnerHTML`, unsanitized HTML), and path traversal (`..` escaping workspace/upload roots).
   - Check outbound HTTP requests for SSRF when URLs come from user input.

4. **Dependencies, Infra & Data Safety**
   - Flag any destructive schema/migration commands, overly permissive CORS (`*` with credentials), disabled TLS verification, or unnecessary new dependencies.

## Output
- **If clean:** report `Security review: PASS` in one line and proceed to commit/PR.
- **If issues found:** list each finding with file + line + concrete fix, and resolve all high/medium findings before committing (fix directly as orchestrator — never delegate security fixes to workers).
