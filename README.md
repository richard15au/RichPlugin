# RichPlugin

[![Antigravity](https://img.shields.io/badge/Google_Antigravity-Framework_%26_Plugin-4285F4?logo=google&logoColor=white)](plugins/rich-plugin-agy/plugin.json)
[![Claude Code](https://img.shields.io/badge/Claude_Code-Plugin-111827?logo=anthropic&logoColor=white)](plugins/rich-plugin/.claude-plugin/plugin.json)
[![Python 3](https://img.shields.io/badge/Worker_%26_Dashboard-Python_3_Stdlib-3776AB?logo=python&logoColor=white)](plugins/rich-plugin-agy/scripts/worker.py)
[![DeepSeek V4.1 Flash](https://img.shields.io/badge/AI%2FML_API-DeepSeek_V4.1_Flash_1214-0D9488)](https://aimlapi.com/)
[![TypeScript](https://img.shields.io/badge/Sandbox-TypeScript_%7C_Vitest_%7C_ESLint-3178C6?logo=typescript&logoColor=white)](package.json)
[![CI + Auto-Merge](https://img.shields.io/github/actions/workflow/status/richard15au/RichPlugin/ci-automerge.yml?label=CI%20%2B%20Auto--Merge)](.github/workflows/ci-automerge.yml)

**Spec-driven multi-agent workflow framework & plugin suite for Google Antigravity and Claude Code.**  
RichPlugin enforces clean separation between orchestrator planning/review and sandboxed worker execution: it injects active `GEMINI.md` guardrails + a `PreToolUse` delegation hook, offloads bulk coding to **DeepSeek V4.1 Flash 1214** workers in parallel git worktrees (with per-role routing and automatic failover), tracks model performance in a built-in leaderboard dashboard, and bundles **ECC**, **Ponytail**, and **UI/UX Pro Max**.

---

## Architecture

![RichPlugin Spec-Driven Multi-Agent Architecture](docs/architecture.jpg)

### End-to-End Agentic Workflow

1. **Active Guardrails (`GEMINI.md` + `PreToolUse` Hook)**: Injects high-priority workspace guardrails into `GEMINI.md` (preserving existing `/learn` rules) and enforces delegation mechanically via `enforce_delegation.py` (blocking direct main-model writes > 60 lines or > 2 code files).
2. **Brainstorming → Obsidian Vault Spec (`brainstorming`)**: Turns rough ideas into structured specs in `vault/specs/<feature>.md` (with scope, acceptance checks, and `## Tasks`) before code is written.
3. **Sandboxed Parallel Workers (`worker.py`)**: Zero-dependency Python 3 tool-calling agent (`read_file`, `edit_file`, `write_file`, `list_files`, `grep_files`, `run_command`, `load_skill`) running against **AI/ML API** (`deepseek/deepseek-v4.1-flash-1214`) with:
   - **Per-Role Routing:** `--role builder` (feature + unit tests), `--role qa` (integration/E2E tests), `--role docs` (`vault/` notes), with optional `AIMLAPI_MODEL_BUILDER|QA|DOCS` overrides and `AIMLAPI_FALLBACK_MODELS` failover.
   - **Parallel Git Worktrees:** `--worktree <name>` runs independent subtasks simultaneously on `worker/<name>` branches.
   - **Live Status & Scoreboard:** Stamps live worker health into each project's `RICHPLUGIN.md` and logs every run to `~/.config/rich-plugin/stats.jsonl` for `richplugin --stats`, `--dashboard`, and `--ab-test`.
   - **Hard Safety Sandboxing:** Blocks `.env`, keys, certs, `.git/`, `vault/specs/`, and `.agents/`; allowlists commands from `.agents/stack.json` (`shell=False`); strips credentials from subprocesses; enforces a 2-strike retry rule.
4. **Design, Review & Double Security Gate**: Pairs **UI/UX Pro Max** (7 design-intelligence skills) + **`visual-qa`** (desktop & mobile pre-PR checks), **ECC** (328 domain/language skills), **Ponytail** (`ponytail-review`), **Systematic Debugging**, and multi-phase **`security-review`** before every commit.
5. **Verification, Changelog & CI Auto-Merge**: Runs `.agents/stack.json` checks, writes `vault/changelog/<YYYY-MM-DD>-<spec>.md`, opens a Conventional Commit PR, and lets **GitHub Actions** verify and squash-merge into `main` (with optional Slack `Stop` alerts).

---

## Tech Stack & Components

| Component | Technology / Implementation | Purpose |
| :--- | :--- | :--- |
| **Antigravity Plugin** | `plugins/rich-plugin-agy/` (`plugin.json`, `hooks.json`, `rules/AGENTS.md`, 9 skills) | Active guardrails, `PreToolUse` delegation hook, `Stop` Slack hook, roles, and workflow skills |
| **Worker & Benchmark** | Python 3 stdlib (`worker.py`, `ab_bench.py`, `dashboard.py`, `enforce_delegation.py`) | Sandboxed tool-calling agent, parallel A/B model benchmarking, and local/self-hostable model dashboard |
| **Primary AI Engine** | AI/ML API (`https://api.aimlapi.com/v1`) — `deepseek/deepseek-v4.1-flash-1214` | Low-cost coding & parallel tool-calling worker with per-role routing and automatic failover |
| **Opt-in Project CLI** | `install-agy.sh` (symlinked as `richplugin`) | Auto-syncing symlinks for **RichPlugin + ECC + Ponytail + UI/UX Pro Max** + `GEMINI.md` / `RICHPLUGIN.md` / `vault/` |
| **Claude Code Edition** | `plugins/rich-plugin/`, `install.sh`, `install.ps1`, `cloud-setup.sh` | Claude Code marketplace plugin (`richard-stack`) using DeepSeek's Anthropic-compatible API |
| **Test Sandbox & CI** | TypeScript 6, Vitest 5, ESLint 10, GitHub Actions (`ci-automerge.yml`, Node 22) | Reference workspace, unit tests, and automated PR verification + squash auto-merge |

---

## Quick Start

### Antigravity + AI/ML API (Opt-in Per Project)

```bash
# 1. Clone once and link the `richplugin` command
git clone https://github.com/richard15au/RichPlugin.git && cd RichPlugin
mkdir -p ~/.local/bin && ln -sf "$PWD/install-agy.sh" ~/.local/bin/richplugin

# 2. Plug into any project (symlinks RichPlugin + ECC + Ponytail + UI/UX Pro Max, creates GEMINI.md, RICHPLUGIN.md & vault/)
cd /path/to/your-project
richplugin

# 3. Add your AI/ML API key once (shared across all opted-in projects)
nano ~/.config/rich-plugin/env   # set AIMLAPI_API_KEY (default: deepseek/deepseek-v4.1-flash-1214)
```

**Everyday commands:**
```bash
richplugin --sync                                   # Update all 4 plugins across every registered project
richplugin --doctor                                 # Verify symlinks, hooks, GEMINI.md, config & live API ping
richplugin --stats                                  # Terminal model comparison leaderboard
richplugin --dashboard                              # Web dashboard on http://127.0.0.1:8787 (HOST=0.0.0.0 to self-host)
richplugin --ab-test "task" modelA modelB           # Parallel A/B benchmark two models in throwaway worktrees
```
Optional flags: `--no-ecc` · `--no-ponytail` · `--no-ui-ux` · `--copy` · `--remove`

### Claude Code

```bash
# Mac / Linux / WSL (per-project — append `-s -- --user` for ~/.claude)
curl -fsSL https://raw.githubusercontent.com/richard15au/RichPlugin/main/install.sh | bash

# Cloud setup script
curl -fsSL https://raw.githubusercontent.com/richard15au/RichPlugin/main/cloud-setup.sh | bash
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/richard15au/RichPlugin/main/install.ps1 | iex
```

### Local Checks

```bash
npm ci && npm run typecheck && npm run lint && npm test
```

---

## Repository Layout

```text
├── install-agy.sh               # Opt-in CLI for Antigravity (RichPlugin + ECC + Ponytail + UI/UX Pro Max)
├── install.sh / install.ps1     # Installers for Claude Code (Mac/Linux/WSL & Windows)
├── cloud-setup.sh               # One-click cloud session bootstrap
├── docs/architecture.jpg        # 16:9 system architecture overview
├── plugins/
│   ├── rich-plugin-agy/         # Antigravity plugin (worker.py, ab_bench.py, dashboard.py, hooks, 9 skills)
│   └── rich-plugin/             # Claude Code plugin (commands, deepseek_agent.sh, skills, hooks)
├── src/                         # TypeScript + Vitest sandbox used to verify workflows
├── vault/                       # Obsidian-compatible specs/, changelog/, and architecture/ templates
└── .github/workflows/
    └── ci-automerge.yml         # PR checks (typecheck, lint, test) + auto-merge
```
