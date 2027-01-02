---
name: security-review
description: "Pre-PR security review gate and multi-phase deep security audit run by the orchestrator. Catches secret leaks, auth/permission regressions, injection vectors, SSRF, and unsafe config/dependency changes."
---

# Security Review (Fast Pre-PR Gate + Deep Audit Mode)

Run **Fast Gate** on every `git diff` before committing/opening a PR. Run **Deep Multi-Phase Audit** when changes touch auth, payments, file uploads, webhooks, external APIs, or when explicitly asked for a security audit.

*(Never delegate security fixes to workers — fix directly as orchestrator.)*

---

## Mode 1: Fast Pre-PR Gate (Default)
1. **Secrets & PII:** Verify no `.env`, API keys, tokens, `.pem`/`.key`, webhook URLs, passwords, or real user data appear in `git diff` or `git status --short`, and none are logged or returned in errors.
2. **Auth & Access Control:** Confirm authentication, authorization, and object-level ownership/tenant checks were not weakened or bypassed.
3. **Input & Injection:** Validate untrusted inputs at boundaries; check SQL (parameterized), shell (`shell=False` / no unescaped interpolation), XSS (no unsanitized HTML), path traversal (`..`), and SSRF.
4. **Data & Config Safety:** Flag destructive migrations, wildcard CORS with credentials, disabled TLS verification, or unnecessary new dependencies.

---

## Mode 2: Deep Multi-Phase Audit (Auth / Payments / APIs / Full Audit)
1. **Phase 1 — Attack Surface Map:** List all entry points touched (HTTP routes, server actions, webhooks, CLI flags, file I/O, background jobs) and identify trust boundaries.
2. **Phase 2 — Identity, Session & RBAC:** Trace every entry point for missing auth middleware, IDOR (direct object ID access without ownership check), privilege escalation, and token/cookie flags (`HttpOnly`, `Secure`, `SameSite`).
3. **Phase 3 — Injection, Deserialization & SSRF:** Audit all DB queries, template rendering, file path joins, redirects, and outbound `fetch`/`urllib` calls for injection, traversal, open redirect, or internal-network SSRF.
4. **Phase 4 — Dependencies, Rate Limits & Secrets:** Check for missing rate limits on sensitive endpoints, overly verbose error responses leaking stack traces, and vulnerable packages.
5. **Phase 5 — Remediation & Regression Test:** Fix all High/Medium findings directly, add a negative test (e.g., unauthorized request returns 401/403, malicious path rejected), and re-run `.agents/stack.json` checks.

## Output
- **Clean:** `Security review: PASS`
- **Findings:** list `[HIGH|MED|LOW] file:line — issue — concrete fix`, and resolve all High/Medium items before committing.
