# RichPlugin

[![Antigravity](https://img.shields.io/badge/Google_Antigravity-Plugin-4285F4?logo=google&logoColor=white)](plugins/rich-plugin-agy/plugin.json)
[![Claude Code](https://img.shields.io/badge/Claude_Code-Plugin-111827?logo=anthropic&logoColor=white)](plugins/rich-plugin/.claude-plugin/plugin.json)
[![Python 3](https://img.shields.io/badge/Worker-Python_3_Stdlib-3776AB?logo=python&logoColor=white)](plugins/rich-plugin-agy/scripts/worker.py)
[![DeepSeek V4.1 Flash](https://img.shields.io/badge/AI%2FML_API-DeepSeek_V4.1_Flash_1214-0D9488)](https://aimlapi.com/)
[![TypeScript](https://img.shields.io/badge/Sandbox-TypeScript_%7C_Vitest_%7C_ESLint-3178C6?logo=typescript&logoColor=white)](package.json)
[![CI + Auto-Merge](https://img.shields.io/github/actions/workflow/status/richard15au/RichPlugin/ci-automerge.yml?label=CI%20%2B%20Auto--Merge)](.github/workflows/ci-automerge.yml)

**Spec-driven multi-agent orchestrator plugin for Google Antigravity and Claude Code.**  
RichPlugin separates high-level planning and code review from bulk implementation: your main agent designs specs, applies a size heuristic, delegates multi-file work to sandboxed **DeepSeek V4.1 Flash 1214** workers (with parallel git worktrees and automatic model failover), runs verification checks + anti-bloat review, and ships clean Pull Requests.

---

## Architecture

![RichPlugin Spec-Driven Multi-Agent Architecture](docs/architecture.jpg)

### End-to-End Agentic Workflow

1. **Brainstorming → Spec (`brainstorming`)**: Turns ambiguous requirements into a structured specification in `vault/specs/<feature>.md` with explicit scope, acceptance checks, and a `## Tasks` checklist — before any application code is written.
2. **Size-Rule Triage (`run-spec` + `size-rule`)**: Estimates total diff size per spec and per subtask:
   - **Small / sensitive changes** (≤ 2 files / ~60 lines, security, migrations, architecture): implemented directly by the orchestrator.
   - **Larger / parallelizable work** (≥ 3 files / ~80+ lines, QA suites, docs): delegated to isolated workers.
3. **Sandboxed Parallel Workers (`worker.py`)**: A zero-dependency Python 3 tool-calling agent (`read_file`, `edit_file`, `write_file`, `list_files`, `grep_files`, `run_command`, `load_skill`) running against **AI/ML API** (`DeepSeek V4.1 Flash 1214`) with:
   - **Scoped Roles**: `--role builder` (feature + unit tests), `--role qa` (integration/E2E tests without editing app code), `--role docs` (`vault/` changelog & architecture notes).
   - **Parallel Git Worktrees**: `--worktree <name>` runs independent subtasks simultaneously on `worker/<name>` branches for squash-merge review.
   - **Automatic Failover**: Seamlessly falls back across `AIMLAPI_FALLBACK_MODELS` on rate limits (`429`), `5xx`, or timeouts.
   - **Hard Safety Guardrails**: Blocks reading/writing `.env`, keys, certs, `.git/`, `vault/specs/`, and `.agents/`; restricts `run_command` to an allowlist from `.agents/stack.json` (with `shell=False`); strips API/GitHub/Slack credentials from subprocesses; enforces a 2-strike retry rule.
4. **Quality, Review & Debugging**: Integrates **Ponytail** (`ponytail-review`) to trim unnecessary abstractions, **ECC** for on-demand domain/language/security skills, and **Systematic Debugging** (Reproduce → Isolate → Root Cause → Minimal Fix + Regression Test) when checks fail.
5. **Verification, Changelog & CI Auto-Merge**: Runs project `typecheck`, `lint`, and `test` commands, ticks completed spec checkboxes, writes `vault/changelog/<YYYY-MM-DD>-<spec>.md`, opens a Conventional Commit PR, and lets **GitHub Actions** verify and squash-merge into `main` (with optional Slack `Stop` notifications).

---

## Tech Stack & Components

| Component | Technology / Implementation | Purpose |
| :--- | :--- | :--- |
| **Antigravity Plugin** | `plugins/rich-plugin-agy/` (`plugin.json`, `hooks.json`, `rules/AGENTS.md`, 8 skills) | Native Antigravity rules, skills, roles, templates, and `Stop` hook |
| **Worker Runtime** | Python 3 stdlib (`plugins/rich-plugin-agy/scripts/worker.py`) | Zero-dependency OpenAI-compatible tool-calling loop, worktrees, sandboxing, and multi-model failover |
| **Primary AI Engine** | AI/ML API (`https://api.aimlapi.com/v1`) — `deepseek/deepseek-v4.1-flash-1214` | Fast, low-cost coding & parallel tool-calling worker with configurable `AIMLAPI_FALLBACK_MODELS` |
| **Opt-in Project CLI** | `install-agy.sh` (symlinked as `richplugin`) | Plugs RichPlugin + **ECC** + **Ponytail** into `.agents/plugins/` per project with auto-stack detection |
| **Claude Code Edition** | `plugins/rich-plugin/`, `install.sh`, `install.ps1`, `cloud-setup.sh` | Claude Code marketplace plugin (`richard-stack`) using DeepSeek's Anthropic-compatible API |
| **Test Sandbox** | TypeScript 6, Vitest 5, ESLint 10 (`src/`, `vault/`) | Reference workspace & unit tests for validating workflows and CI |
| **CI/CD** | GitHub Actions (`.github/workflows/ci-automerge.yml`, Node 22) | Automated `typecheck`, `lint`, `test`, and squash auto-merge on PRs |
| **Notifications** | `notify.sh` (Slack Incoming Webhook) | Optional turn-completion alerts (silent no-op when unconfigured) |

---

## Quick Start

### 1. Google Antigravity + AI/ML API (Opt-in Per Project)

Clone once and link the `richplugin` CLI:

```bash
git clone https://github.com/richard15au/RichPlugin.git
cd RichPlugin
chmod +x install-agy.sh
mkdir -p ~/.local/bin && ln -sf "$PWD/install-agy.sh" ~/.local/bin/richplugin
```

Configure your AI/ML API key once (shared across all projects you opt into, overridable per project in `.env`):

```bash
mkdir -p ~/.config/rich-plugin && chmod 700 ~/.config/rich-plugin
cp plugins/rich-plugin-agy/templates/env.example ~/.config/rich-plugin/env
chmod 600 ~/.config/rich-plugin/env
# Edit ~/.config/rich-plugin/env and set AIMLAPI_API_KEY (and optional AIMLAPI_FALLBACK_MODELS)
```

Plug RichPlugin + ECC + Ponytail into any project directory:

```bash
cd /path/to/your-project
richplugin                # Plugs in RichPlugin + ECC + Ponytail and scaffolds .agents/stack.json & vault/
richplugin --no-ecc       # Skip ECC
richplugin --no-ponytail  # Skip Ponytail
richplugin --remove       # Unplug all three from this project
```

Verify your resolved worker configuration (API key masked):

```bash
python3 .agents/plugins/rich-plugin/scripts/worker.py --dry-run-config
```

### 2. Claude Code Edition

**Mac / Linux / WSL (per-project):**
```bash
curl -fsSL https://raw.githubusercontent.com/richard15au/RichPlugin/main/install.sh | bash
```

**Mac / Linux / WSL (user-level `~/.claude`):**
```bash
curl -fsSL https://raw.githubusercontent.com/richard15au/RichPlugin/main/install.sh | bash -s -- --user
```

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/richard15au/RichPlugin/main/install.ps1 | iex
```

**Cloud setup script:**
```bash
curl -fsSL https://raw.githubusercontent.com/richard15au/RichPlugin/main/cloud-setup.sh | bash
```

### 3. Local Sandbox Checks

```bash
npm ci
npm run typecheck
npm run lint
npm test
```

---

## Repository Layout

```text
├── install-agy.sh               # Opt-in per-project installer for Antigravity (RichPlugin + ECC + Ponytail)
├── install.sh / install.ps1     # Installers for Claude Code (Mac/Linux/WSL & Windows)
├── cloud-setup.sh               # One-click cloud session bootstrap
├── plugins/
│   ├── rich-plugin-agy/         # Antigravity plugin (worker.py, 8 skills, roles, hooks, templates)
│   └── rich-plugin/             # Claude Code plugin (commands, deepseek_agent.sh, skills, hooks)
├── src/                         # TypeScript + Vitest sandbox used to verify workflows
├── vault/                       # Obsidian-style specs/, changelog/, and architecture/ templates
└── .github/workflows/
    └── ci-automerge.yml         # PR checks (typecheck, lint, test) + auto-merge
```
