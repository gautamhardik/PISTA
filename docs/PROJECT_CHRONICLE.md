# Project Chronicle — PISTA

> **Last updated:** 2026-12-04 · **Status:** IN-PROGRESS · **Headline result:** validation PR-AUC 0.545 / ROC-AUC 0.913 (optimistic, see §7)
> **Deadline:** TBD · **Full history:** [`docs/chronicle_archive/`](chronicle_archive/)

**How to read this file.** Sections 0–2 tell you where things stand right now. Sections 3–7 describe the system, its inputs, outputs and results. Sections 8–11 are the lessons. Section 13 is the session log. Sections 0–12 are edited in place to stay current. Section 13 is append-only and keeps only the latest ~10 sessions; older ones move to the archive.

---

## 0. Briefing (read this first)
- **Task:** PISTA (formerly "RiskGuard") is a payment-fraud scoring demo: a LightGBM model trained on the IEEE-CIS dataset, served by a FastAPI backend with a Next.js frontend and a Razorpay test-mode integration.
- **Where we are:** a static audit on 2026-12-04 found about 60 problems. A fix pass, pushed to GitHub `main` as commits `55bbd6f` and `937ca98`, removed the hard-coded fallbacks and fake telemetry, fixed the backend bugs, added an optional API key, made CI gate, and corrected README/SUBMISSION claims. Backend: 35 tests pass. Unrelated agent-workflow scaffolding and the unlicensed music were removed (358 files with the three dependent video scripts; 173 tracked files remain). Not fixed: leaked credentials in git history, ML methodology. See §2 and §13.
- **What the system is:** our code = backend (`backend/app`), frontend (`frontend/src`), notebooks. Borrowed = LightGBM, FastAPI, SQLAlchemy, Next.js, IEEE-CIS data (Kaggle), Razorpay API.
- **Main strategic fact:** the reported model metrics come from the same validation set used for early stopping, thresholds and calibration, and serving does not reproduce training features. Metrics do not describe what the API serves.
- **Next decision (user):** rotate the leaked Neon and Razorpay credentials, then decide on a git history rewrite.
- **Rules you must not break:** see §8 (no hard-coded numbers presented as measurements; no silent fallbacks; no secrets in the repo).

## 1. Project Overview
| Item | Value |
| :--- | :--- |
| Goal | Real-time fraud risk scoring demo with case management and payment-gateway integration |
| Users / stakeholders | Repo owner; hackathon reviewers (GitLab hackathon submission, see `SUBMISSION.md`) |
| Success metric (exact definition) | PR-AUC on the chronological validation split (days 140–182) |
| Constraints | No raw training data in the repo; model cannot be retrained from the repo alone |
| Key external rules / decisions | Repo is public on GitHub (`gautamhardik/PISTA`), MIT licence |

## 2. Current State & Next Steps
**Live / pending:** GitHub and GitLab `main` carry the fix pass, and both Vercel projects were deployed by hand with the Vercel CLI on 2026-12-04 (backend `backend-hhsdtujgc`, frontend `frontend-8ikn3he0q`). Git pushes do not trigger Vercel deployments (GitHub shows no deployment records), so every code change needs a manual `vercel deploy --prod` in `backend/` and `frontend/`.

**Prioritised queue:**
1. **[P0]** Rotate Neon DB password and Razorpay key/webhook secret (user) — *done when:* old values are rejected by the providers.
2. **[P0]** Remove leaked values from git history (needs force-push; user decision) — *done when:* `git log -S` finds neither value.
3. **[P1]** ML: create an untouched test split, fit calibrator out-of-sample, persist encoders, make serving features match training — *done when:* notebooks rerun end to end from raw data and one run produces all shipped artifacts.
4. **[P1]** Check the Vercel backend can load LightGBM after deploy: `/readiness` must answer 200. Set `PISTA_API_KEY`, `ALLOWED_ORIGINS` and the Razorpay variables on every deployment; set `NEXT_PUBLIC_API_URL` on the frontend deployment (the default is now `http://localhost:8000`).
5. **[P2]** Rewrite the SUBMISSION.md video narration, which still describes the agent demo as autonomous (user decision).

**Open decisions for the user:** history rewrite; scaffolding/music removal; whether the deployed Vercel backend can load LightGBM (if not, `/predict` now returns 503 instead of canned scores).

## 3. Methodology — How the System Works Now
| Stage / component | What it does | Origin | File |
| :--- | :--- | :--- | :--- |
| Preprocessing | Builds the 492-column row from request fields; missing columns are NaN | ours | `backend/app/services/preprocessing_service.py` |
| Model | LightGBM booster (320 trees, 492 features) + isotonic calibrator (JSON) | ours, trained with LightGBM | `backend/artifacts/champion/` |
| Policy | calibrated p < 0.25 approve, < 0.75 review, else block | ours | `backend/app/services/risk_service.py` |
| Explanations | LightGBM `pred_contrib`, top 5 by absolute value | library | `backend/app/services/explanation_service.py` |
| Persistence | SQLAlchemy, SQLite by default, `DATABASE_URL` override (psycopg2 for PostgreSQL) | library | `backend/app/core/database.py` |
| Access control | Optional shared key `PISTA_API_KEY` checked on `/api/v1` (not the webhook); CORS from `ALLOWED_ORIGINS` | ours | `backend/app/core/security.py`, `backend/app/main.py` |
| Analytics | `/analytics/live` counts recorded rows per window; `/analytics/summary` reads the validation CSV | ours | `backend/app/api/routes/analytics.py` |
| Razorpay | order create, signature verify, webhook (test mode) | ours + Razorpay API | `backend/app/services/razorpay_service.py` |
| Frontend | Next.js 16 dashboard | ours | `frontend/src` |

## 4. Inputs
| Input | Location | Size / shape | Notes |
| :--- | :--- | :--- | :--- |
| IEEE-CIS Fraud Detection data | not in repo (gitignored `Data/`) | 590,540 train rows [UNVERIFIED, from notebooks] | Kaggle competition data; licence: competition rules |
| Champion artifacts | `backend/artifacts/champion/` | model, calibrator, schema, metadata | committed binaries |

## 5. Outputs & Artifacts
| Artifact | Location | Status |
| :--- | :--- | :--- |
| Audit report (2026-12-04) | outside the repo, session file `PISTA_AUDIT.md` | reference for the fix pass |
| Validation reports | `output/reports/*.csv, *.json` | from notebook runs; runs are not mutually consistent (§11) |

## 6. Results Ledger
| ID | Date | What changed | Result | Δ vs best | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- |
| R1 | 2026-08-21 (metadata timestamp) | Champion LightGBM export | PR-AUC 0.545, ROC-AUC 0.913, Brier 0.0234 (`backend/artifacts/champion/metadata.json`) | — | Optimistic: no untouched test set, calibrator scored in-sample |
| T1 | 2026-12-04 | Baseline test run before fixes | `python -m pytest -q` in `backend/`: 12 passed | — | Tests have weak assertions |
| T2 | 2026-12-04 | After fix pass (+23 tests in `tests/test_hardening.py`) | `python -m pytest -q`: 35 passed; `ruff check backend/app backend/tests`: clean; `ruff check --select S --ignore S101 backend/app`: clean | +23 tests | Local run, Python 3.13.9, Windows |
| T4 | 2026-12-04 | First GitHub Actions run on `937ca98` | Run 47370456201: backend (lint, security lint, tests) and frontend (type check, build) jobs passed; ESLint step is non-blocking | — | Source: `gh run watch` output |
| T6 | 2026-12-04 | GitHub Actions on `35933c6` (lint now blocking) | Run 47376288489: attempt 1 failed in the frontend Build step (`next/font/google` could not download the Outfit font); attempt 2 passed all steps with no code change | — | Build depends on fonts.gstatic.com being reachable |
| T7 | 2026-12-04 | Frontend lint warnings removed | `eslint src`: 0 problems (was 47 warnings); `tsc --noEmit`: exit 0; `next build`: compiled | -47 warnings | Local run |
| T9 | 2026-12-04 | GitLab pipeline 3154863948 on `2c4fbbe` (scan without caches) | All 12 automated jobs passed, including `secure:secret_detection` and both Docker image builds; pipeline status `manual`, waiting on `govern:human_approval_gate` | — | Source: GitLab pipelines API |
| T8 | 2026-12-04 | First GitLab pipeline with the new CI (`9543855`, pipeline 3154840495) | Passed: `lint:backend`, `lint:frontend`, `verify:test_suites`, `verify:latency_benchmark`, `secure:security_lint`, `secure:crypto_hmac_audit`. Failed: `secure:secret_detection`. Skipped: 6 later jobs | — | Source: GitLab pipelines API; cause of failure not yet known |
| T10 | 2026-12-04 | Vercel production backend after bundling libgomp | `/readiness` 200 `model_loaded: true` (3 of 3 probes); `/predict` 200 with real score; CORS header allows the frontend origin; `/analytics/live?timeframe=forever` 400 (new code) | — | Source: curl against the live URLs |
| T5 | 2026-12-04 | Frontend lint fix | `eslint src`: 0 errors, 47 warnings (was 24 errors); `tsc --noEmit`: exit 0; `next build`: 10 routes prerendered; `npm run lint`: exit 0 | -24 errors | Local run; pages not exercised in a browser |
| T3 | 2026-12-04 | Frontend after fix pass | `tsc --noEmit`: exit 0; `next build`: 10 routes prerendered (reported by the frontend work, tsc re-run confirmed); `eslint src`: 24 errors, 49 warnings | — | Lint not clean |

## 7. Evaluation — What to Trust
- Split is chronological (train days 0–140, validation 140–182); no leakage found in feature construction.
- There is **no untouched labelled test set**. Validation was used for early stopping, model selection, thresholds, calibration and reporting.
- Calibrator was fit and scored on the same data; band fraud rates are in-sample.
- Serving features differ from training features (history statistics are constants; encoders were not saved).

## 8. Rules & Invariants
| # | Rule | Why (evidence) |
| :--- | :--- | :--- |
| 1 | No hard-coded number may be presented as a measurement | Audit §2: fabricated telemetry and fallback scores |
| 2 | A failed dependency returns an error, never a canned success | Audit 2.1, 2.2 |
| 3 | No secrets or placeholder secrets in code defaults | Audit 1.1–1.3 |
| 4 | README claims must be reproducible from the repo | Audit §3 |
| 5 | Client-supplied checkout metadata never sets amount, card id or model features | Audit 5.2; `RazorpayTransactionAdapter` |
| 6 | Scripts must not overwrite tracked source with embedded copies | `scripts/duo_agent_demo.py` used to rewrite `signature.py` from a hard-coded string |

## 9. Dead Ends (negative knowledge)
| Approach | Result | Root cause | Rule going forward |
| :--- | :--- | :--- | :--- |
| Heuristic score fallback when the model cannot load | Returned canned 0.8842 / 0.3540 / 0.0125 labelled as LightGBM output | Model load failures on serverless were hidden | Rule 2 |
| Frontend mock fallback on any API error | UI showed canned predictions and "saved" writes with no backend | Demo resilience was implemented as silent substitution | Sample data only behind `NEXT_PUBLIC_DEMO_MODE=true`, always labelled |
| Synthesising `V258`/`C13` from the amount in preprocessing | Score reacted to typed amounts through invented inputs | Demo responsiveness put ahead of correctness | Missing inputs stay NaN |

## 10. Lessons (strategic)
- Deleting a file does not remove a secret from git history; rotation is the only real fix.

## 11. Known Issues & Uncertainties
- Leaked Neon DB password and Razorpay test key/webhook secret remain in public git history (commits `144f2bf`, `2171d1e`, `edeabb2`, `769ec9c`, `3ee6af1`, `d27eefb`). Not rotated as of 2026-12-04.
- `metadata.json` says auto-approve 98.12%; `output/reports/risk_band_operational_summary.csv` says 94.50%. Conflict unresolved.
- Notebooks 3, 4, 5 report different values for the same quantities (F1 at 0.5: 0.3854 vs 0.285); artifacts come from different runs.
- ML methodology findings (audit §4) are not fixable without the raw data and a retrain.
- No real user authentication; only an optional shared API key. The case audit actor is a self-declared `X-Actor` header.
- Vercel deployment (2026-12-04, via CLI): production env vars set on the backend project: `DATABASE_URL=sqlite:////tmp/pista.db` (ephemeral: data is lost whenever the function instance recycles), `ALLOWED_ORIGINS=` the frontend URL. Frontend project: `NEXT_PUBLIC_API_URL=` the backend URL. `PISTA_API_KEY` is set on the backend project and the same value is set as `NEXT_PUBLIC_API_KEY` on the frontend project, so `/api/v1` requires the `X-API-Key` header (`/health` and `/readiness` stay open). Because the frontend sends it from the browser, the key is visible in the public JavaScript bundle: it keeps out anonymous callers but is not a secret. The key value is stored only in the Vercel project settings (rotate it by changing both variables and redeploying both projects). No Razorpay variables are set, so the payment endpoints answer 503. Demo mode is off.
- Vercel production could not load LightGBM (`libgomp.so.1: cannot open shared object file`) while preview deployments of the identical build could; cause of the difference not found. Fixed by bundling the library: `backend/vendor/libgomp.so.1` (copy from the scikit-learn Linux wheel, internal name patched, see `backend/vendor/NOTICE.md`), loaded by `_ensure_openmp()` in `model_service.py` only when the host has none. After the fix production `/readiness` returns 200 with `model_loaded: true` and `/api/v1/predict` returns a real model score (raw 0.6946, calibrated 0.1007 for the test payload, response source: curl).
- Not verified: the frontend pages in a browser against the live backend (only that the bundle contains the backend URL and that CORS allows the frontend origin).
- The old `pista` Vercel project (no domain) and the other projects in the same Vercel account were not touched.
- Not verified: PostgreSQL path (`psycopg2-binary` added to requirements but never run against a database). The Docker images build in GitLab CI (T9) but the containers were not run.
- Not verified: frontend against a live backend, and demo mode, were not exercised in a browser. This includes the reload/retry buttons after the data-loading restructure of 2026-12-04.
- Font rendering after the switch to `@fontsource` was not checked in a browser.
- `SUBMISSION.md` video narration and `.gitlab/duo` flow texts still describe an autonomous agent; `scripts/duo_agent_demo.py` is a scripted walkthrough.
- Frontend home/model pages still show static metric text (PR-AUC 0.5450, ROC-AUC 0.9130, "PostgreSQL 16"); `src/lib/store.tsx` seeds one sample case.
- Existing SQLite files keep old 8-character transaction ids; new ids are 16 hex characters. No migration is needed (column is 64 wide).

## 12. Environment & How to Run
- Setup: Python with `backend/requirements.txt`; Node for `frontend/`.
- Main commands (verified to work):
```
cd backend && python -m pytest -q
python -m ruff check backend/app backend/tests
python scripts/duo_agent_demo.py        # scripted walkthrough, restores signature.py
cd frontend && node node_modules/typescript/bin/tsc --noEmit
```
- Workspace map:
```
PISTA/
├── backend/        FastAPI service, artifacts, tests
├── frontend/       Next.js app
├── Notebooks/      5 training/evaluation notebooks
├── output/reports/ validation reports
└── docs/PROJECT_CHRONICLE.md
```

## 13. Session Log (newest first; keep ~10, older → archive)
### S-2026-12-04 — Audit fix pass
- **Intent:** fix the findings of the 2026-12-04 audit that can be fixed in code and docs. Credential rotation deferred by the user.
- **Changes:**
  - `+ docs/PROJECT_CHRONICLE.md`, `+ .github/workflows/ci.yml`, `+ backend/app/core/security.py`, `+ backend/tests/conftest.py`, `+ backend/tests/test_hardening.py`, `+ backend/artifacts/champion/risk_band_operational_summary.csv` (copy of the report CSV), `+ frontend/.env.example`, `+ frontend/src/components/layout/DemoBanner.tsx`
  - `~ backend/app/core/config.py` (no placeholder secrets, API key, CORS origins, batch limit), `~ main.py`, `~ database.py` (asyncpg URL normalised, SQLite pool args fixed)
  - `~ backend/app/services/model_service.py` (no heuristic fallback, real readiness), `~ preprocessing_service.py` (no synthesised V258/C13), `~ risk_service.py`, `~ velocity_cache.py` (bounded, locked), `~ razorpay_service.py`, `~ integrations/razorpay/adapter.py`, `~ signature.py`
  - `~ backend/app/api/routes/prediction.py` (batch fixed, fast_mode real, 16-hex ids, 503 without model), `~ analytics.py` (real counts, CSV summary, state machine, actor header), `~ payments.py` (replay/order/amount checks, webhook dedup by constraint), `~ health.py` (`/readiness`, 503), `~ model.py`, `~ schemas/*`, `~ db/repositories.py`
  - `~ backend/requirements.txt` (+psycopg2-binary), `~ backend/Dockerfile` (non-root, no tests in image), `~ docker-compose.yml`, `~ .env.example`, `~ deploy/gcp/deploy_to_cloud_run.sh` (requires `PISTA_API_KEY`), `~ backend/artifacts/champion/metadata.json` (`optimal_f1_score` renamed `optimal_f1_threshold`)
  - `~ .gitlab-ci.yml` (no `|| true`; gitleaks and security lint blocking; deploy only with a key; approval blocking), `~ .gitlab/duo/mcp/pista_mcp_server.py`, `~ mcp_config.json`, `~ .gitlab/duo/flows/supervised_release_gate.yml`, `~ scripts/duo_agent_demo.py` (rewritten as an honest scripted walkthrough)
  - `~ README.md`, `~ SUBMISSION.md` (benchmark table from the CSV, real sample response, real test counts, limitations, 0.33 t estimate, local paths removed)
  - `~ frontend/src/lib/api.ts` and pages under `frontend/src/app/` (errors shown instead of mock data; demo mode opt-in and labelled; hard-coded Razorpay key id removed), `~ frontend/next.config.ts` (build no longer ignores type errors), `~ frontend/.gitignore`
- **Results:** backend `python -m pytest -q`: 35 passed (was 12). `ruff check` clean, including the `S` security rules. `python scripts/duo_agent_demo.py`: bug caught, suite passed. Frontend `tsc --noEmit` exit 0; ESLint 24 errors remain.
- **Problems & causes:** `create_engine` crashed on `sqlite:///:memory:` because pool arguments were passed for SQLite (fixed). The old demo script would have overwritten the patched `signature.py` with an embedded copy (rewritten to back up and restore).
- **Decisions:** work directly on `main` (user choice); committed and pushed on the user's instruction as `55bbd6f` (removals) and `937ca98` (fixes). Kept a demo path for the Razorpay presets behind `RAZORPAY_ALLOW_CLIENT_OVERRIDES` (default off, labelled in the response). Frontend lint left non-blocking but visible. ML findings left open (need data and a retrain).
- **Later the same day (user approved removal):** `- .agent/`, `- .agents/` (includes five third-party mp3 tracks with no licence), `- .gsd/`, `- adapters/`, `- GSD-STYLE.md`, `- PROJECT_RULES.md`, `- VERSION`, `- model_capabilities.yaml`, `- skills-lock.json`, `- scripts/validate-*`, `- scripts/search_repo.*`, `- scripts/setup_search.*`, the two agent-instruction files in `frontend/` (regenerated by `next dev`, so they are now in `frontend/.gitignore`). 355 deletions staged with `git rm`; `git ls-files | wc -l` = 176. Backend tests after removal: 35 passed. The files remain in git history.
- **Then (user approved):** `- scripts/build_brag_video.py`, `- scripts/build_master_audio.py`, `- scripts/build_masterpiece_video.py` (they loaded the removed music track). No tracked file referenced them (`git grep`). `git ls-files | wc -l` = 173.
- **Then (user request):** `- scripts/finalize_masterpiece.py` (depended on the deleted video scripts and contained a local machine path). No other tracked file referenced it. It remains in git history.
- **Then (user request): frontend lint errors fixed.** `~ frontend/src/app/{activity,analytics,cases,chargebacks,settings}/page.tsx` (data loading moved into the effect with a `reloadKey` state; buttons and retry bump the key), `~ analyze/page.tsx` (typed Razorpay objects, static import of `presets.json` instead of `require`), `~ result/page.tsx`, `~ lib/api.ts` (`any` replaced with `unknown` or concrete types), `~ components/visuals/{ParticleField,RiskScoreRing}.tsx`. ESLint is now a blocking step in `.github/workflows/ci.yml` and in the `lint:frontend` job of `.gitlab-ci.yml`. Behaviour change: on the analytics page the spinner on a timeframe change is set in the click handler. 47 lint warnings (unused imports, hook dependencies) remain.
- **Then (user approved): fonts self-hosted.** `~ frontend/src/app/layout.tsx` (the six `next/font/google` families replaced by `@fontsource/*` latin CSS imports), `~ frontend/src/app/globals.css` (`--font-*` variables defined in `:root`), `~ frontend/package.json`, `~ package-lock.json` (+6 `@fontsource` packages, all OFL-licensed fonts). Local `next build` succeeds with 15 woff2 files bundled and no network download; `tsc` clean; lint 0 errors. Fonts were not compared visually in a browser; `next/font` fallback metric adjustment is no longer applied.
- **Then (user request): 47 lint warnings fixed.** All were unused code: 41 unused imports removed across `frontend/src/app/*/page.tsx` and `lib/store.tsx`; `- PIE_TIER_COLORS` (analytics), `- copiedKey` state (settings), `- activeTab` state and its four hover handlers (home page; the value was never read), unused `model` destructure (result), and the unused text parameter of `api.submitDisputeEvidence` (the call is a simulation and never sent the text). No visible behaviour change intended; not checked in a browser.
- **Then (user request): pushed to GitLab.** `main` fast-forwarded from `788d408` to `9543855` on `gitlab.com/gautamhardik/pista-devsecops-autopilot` (remote `gitlab` added locally). Pipeline result: see T8.
- **Then: GitLab secret scan failure diagnosed.** The public report artifact of job 18659762133 lists 2 findings, both rule `gitlab-cicd-job-token` in `frontend/.next/cache/turbopack/.../00000005.sst`: the restored CI build cache, not a tracked file. Fix: `~ .gitlab-ci.yml`, the scan job now runs with `cache: []` and `dependencies: []`, plus `--verbose` so findings print (redacted) in the log.
- **Then: checked the Vercel deployments.** Neither redeployed; details in §11. No change made to the deployments.
- **Then (user request): deployed both to Vercel with the CLI.** `+ backend/vendor/libgomp.so.1`, `+ backend/vendor/NOTICE.md`, `~ backend/app/services/model_service.py` (`_ensure_openmp`), `~ backend/.gitignore`, `~ frontend/.gitignore` (Vercel CLI added `.env*` and `.vercel`). Backend project env: `DATABASE_URL`, `ALLOWED_ORIGINS` (values not recorded here); frontend project env: `NEXT_PUBLIC_API_URL`. First two backend production deploys still had no model (host lacks libgomp); third deploy with the bundled library loads it. Several earlier deploy attempts printed `Error: fetch failed` from the CLI while the deployment itself completed.
- **Then (user request): API key set on the live backend.** Generated a random 43-character key; set `PISTA_API_KEY` (backend, production) and `NEXT_PUBLIC_API_KEY` (frontend, production); redeployed backend (`backend-nbs04ueko`) and frontend (`frontend-hoslyx78u`). Checked with curl: `/api/v1/predict` returns 401 with no key and with a wrong key, 200 with the right key; `/health` and `/readiness` return 200; the CORS preflight for the frontend origin allows the `X-API-Key` header; one file of the live frontend bundle contains the key. Not checked: the pages in a browser.
- **Next:** see §2.

## 14. Glossary
| Term | Meaning |
| :--- | :--- |
| Champion | The LightGBM model served by the API |
| PR-AUC | Area under the precision-recall curve |
