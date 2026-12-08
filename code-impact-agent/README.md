# Code Change Impact Agent

The MVP compares a pull-request diff, extracts changed Python/Java/JavaScript symbols, searches the target revision for likely references, calculates a deterministic 0–100 risk score, and publishes a report to the GitHub Actions summary and (for same-repository PRs) a single updated PR comment.

The analyzer is heuristic, not a complete compiler call graph. Cross-language references, reflection, dynamic dispatch, generated code, and framework wiring may be missed or reported as likely references. Treat findings as review evidence, not proof that every dependency was found.

## What is included

- Python symbol extraction with the standard-library AST module; lightweight Java and JavaScript/JSX signature extraction.
- Existing-versus-modified diff analysis and repository-wide textual reference discovery.
- Deterministic weighted scoring: blast radius (40), contract/API (25), logic/state (20), test gap (15).
- Optional Gemini or OpenAI semantic enrichment. AI may improve summary/actions, but cannot override the deterministic score or static dependency map.
- GitHub Actions workflow that runs trusted analyzer code from the PR base against the PR checkout. It does not execute PR scripts or provide AI secrets to the analyzer.
- Eclipse External Tools launch configuration for local working-tree analysis.

The GitHub workflow is advisory: a high score does not fail CI. It runs static analysis for fork PRs and skips writing a PR comment when the token is read-only. The report remains available in the Actions job summary. Enable a blocking policy only after the team calibrates scores and explicitly changes the workflow.

## Requirements

- Python 3.10+ (the workflow currently uses Python 3.12).
- Git available on `PATH`.
- GitHub Actions enabled for the repository.

## Local setup

From the `code-impact-agent` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Local web UI

Install the optional UI dependency and start the app from the `code-impact-agent` directory:

```powershell
python -m pip install -r requirements-ui.txt
python -m streamlit run ui_app.py --server.address 127.0.0.1
```

Open the local address printed by Streamlit (normally `http://localhost:8501`). Enter the target repository folder, base ref, and head ref, then choose **Analyze changes**. The default head `WORKTREE` includes local uncommitted changes; use `HEAD` to analyze the current commit. Fetch the base branch first if `origin/main` is not available locally.

The UI shows the score on a gauge and the weighted risk dimensions as horizontal charts, along with changed symbols, likely impacted modules, recommended actions, and a JSON download. Gemini enrichment is optional; the key is entered as a password, passed only to the local analyzer process for that run, and not saved to disk. Only enable it for repositories approved for transmission to your Gemini provider. The UI binds to localhost and is intended for local development, not public hosting.

Analyze uncommitted changes in an Eclipse working tree:

```powershell
python impact_agent.py --repo ..\your-application --base HEAD --head WORKTREE
```

Compare commits/branches:

```powershell
python impact_agent.py --repo ..\your-application --base origin/main --head HEAD `
  --json-out impact-report.json --md-out impact-report.md
```

Compare two snapshots without Git:

```powershell
python impact_agent.py --old C:\src\before --new C:\src\after
```

Optional threshold marker (0–100):

```powershell
python impact_agent.py --repo ..\your-application --base HEAD~1 --head HEAD --block-threshold 85
```

`--fail-on-critical` returns exit code 1 when the configured threshold is reached. The included GitHub workflow intentionally does not pass this flag.

## Eclipse setup

1. Import this repository root as an Eclipse project, or copy `eclipse/Code_Impact_Check.launch` into another project.
2. Ensure `python` resolves to the virtual environment interpreter in Eclipse's PATH, or edit the launch configuration location to the interpreter path.
3. Use **Run → External Tools → External Tools Configurations… → Import** and select `eclipse/Code_Impact_Check.launch`.
4. Run `Code_Impact_Check` to analyze the project's uncommitted working-tree changes.

The checked-in launch file assumes this repository root is the Eclipse project and runs the analyzer from `code-impact-agent/`. When copying the analyzer to another project, update the script path in the launch arguments and point `--repo` at the application's Git root.

## GitHub Actions

The workflow is at `.github/workflows/code-impact-review.yml`. It triggers on PR open, update, reopen, and ready-for-review.

1. Push the workflow and `code-impact-agent` folder to the default branch.
2. Confirm Actions are enabled and the repository allows the workflow's `pull-requests: write` permission if you want same-repository PR comments.
3. Open or update a PR. The workflow summary contains the report; a same-repository PR also receives an updated bot comment.
4. Fork PRs receive a read-only analysis and Actions summary; no write token or AI key is provided to PR-controlled code.

For safety, the job checks out the analyzer from the PR base separately from the PR source. It runs the trusted base version of the analyzer against the PR repository data. Keep the workflow permissions minimal and review future changes that execute PR-controlled files.

## Optional Gemini enrichment

Without a key the analyzer works offline and uses the static heuristic report. To enable Gemini for a local run:

```powershell
$env:AGENT_PROVIDER = "gemini"
$env:AGENT_API_KEY = "<your-approved-Gemini-API-key>"
$env:AGENT_MODEL = "gemini-2.5-flash"
python impact_agent.py --repo ..\your-application --base HEAD~1 --head HEAD
```

Do not put keys in source control or expose them to untrusted pull-request code. The bundled GitHub workflow deliberately does not pass an AI key to the analyzer. Add a separate, reviewed trusted execution design before enabling AI in CI. Confirm your organization's code-sharing, retention, and provider policy before sending source context to any AI service.

If configured AI enrichment fails, the command exits with an explicit error instead of presenting the static report as if AI analysis succeeded. Run again without AI variables to use the offline analyzer.

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

## Scoring and limitations

| Dimension | Maximum |
| --- | ---: |
| Blast radius / references | 40 |
| Contract and API stability | 25 |
| Logic and state complexity | 20 |
| Test coverage gap | 15 |

Score bands: 0–30 low, 31–60 medium, 61–84 high, and 85–100 critical. The score is a prioritization signal, not a probability of failure. Reference discovery currently uses symbol-name matching and can include false positives; source-only analysis ignores non-code changes. Review all high-impact findings and run the project's own tests.

## Repository layout

```text
.github/workflows/code-impact-review.yml
code-impact-agent/
  impact_agent.py
  ui_app.py
  schemas.py
  requirements.txt
  requirements-dev.txt
  requirements-ui.txt
  eclipse/Code_Impact_Check.launch
  tests/
```
