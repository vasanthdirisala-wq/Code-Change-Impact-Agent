# Code Change Impact Agent: Auto-Review & Risk Score

A lightweight, multi-language (**Python**, **Java**, **JavaScript/JSX**) code review and impact analysis agent. It compares **existing vs. modified code**, maps **cross-module interconnections (blast radius)** across your repository, and produces a deterministic **0–100 Risk Score**—working locally in **Eclipse IDE** (pre-push) and automatically in **GitHub Actions** (PR gatekeeper).

## Features

- **Existing vs. Modified Code Comparison**: Analyzes `git diff` (committed PRs or Eclipse local `WORKTREE` changes) or two directory snapshots (`--old` vs `--new`).
- **Multi-Language Symbol Extraction**:
  - **Python** (`.py`) via built-in `ast`
  - **Java** (`.java`) via structured signature & class/method parser
  - **JavaScript / JSX** (`.js`, `.jsx`) via function/class/export parser
- **Cross-Module Dependency Mapper**: Scans all files in the repository to find every downstream caller, import, or reference to modified symbols.
- **Deterministic 0–100 Weighted Risk Score**:
  - **Blast Radius (40 pts)**: Number of downstream modules/files referencing changed symbols
  - **Contract & API Stability (25 pts)**: Signature, parameter, return, or exception-handling changes
  - **Logic & State Complexity (20 pts)**: Changes touching auth, payments, transactions, DB, concurrency, or state
  - **Test Coverage Gap (15 pts)**: Whether corresponding unit/integration tests were updated
- **Gatekeeping Thresholds**:
  - `0–30`: Low Risk
  - `31–60`: Medium Risk
  - `61–84`: High Risk
  - `85–100`: Critical Risk (blocks PR merge when `--fail-on-critical` is enabled)
- **Optional AI Semantic Enrichment**: Works 100% offline with static + heuristic analysis, or set `AGENT_API_KEY` (OpenAI or Gemini) for LLM-powered semantic reasoning constrained to the Pydantic JSON schema.

## Quick Start

### 1. Local CLI / Pre-Push Check
```bash
pip install pydantic requests

# Compare uncommitted Eclipse/working-tree changes against HEAD
python3 impact_agent.py --repo /path/to/your/repo --base HEAD --head WORKTREE

# Compare two branches or commits (e.g. PR diff)
python3 impact_agent.py --repo /path/to/your/repo --base origin/main --head HEAD

# Compare two folders directly (no Git required)
python3 impact_agent.py --old /path/to/old_version --new /path/to/modified_version
```

### 2. Eclipse IDE Integration (Zero Heavy Plugins)
1. Use Eclipse's built-in **EGit** to stage, commit, and push to GitHub.
2. Import `eclipse/Code_Impact_Check.launch` via **Run → External Tools → External Tools Configurations...** (or place it in your project root and refresh).
3. Run **Code_Impact_Check** before pushing to see the Risk Score, impacted modules, and recommended actions directly in the Eclipse Console.

### 3. GitHub Actions PR Gatekeeper
1. Copy `impact_agent.py`, `schemas.py`, and `.github/workflows/code-impact-review.yml` into your repository.
2. *(Optional)* Add `AGENT_API_KEY` in **Settings → Secrets and variables → Actions** for AI semantic review.
3. Open a Pull Request—the workflow automatically posts the Impact & Risk Report comment and blocks merging if `overall_risk_score >= 85`.
