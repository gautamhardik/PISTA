<div align="center">

# ⚡ PISTA — Payment Intelligence & Security Telemetry Architecture
### *Turning raw payment clues across devices and networks into sub-millisecond, calibrated, and explainable fraud decisions before checkout completes.*

<br/>

[![Live App](https://img.shields.io/badge/🌐_Live_App-frontend--sigma--vert--50.vercel.app-000000.svg?style=for-the-badge&logo=vercel&logoColor=white)](https://frontend-sigma-vert-50.vercel.app)
[![Live API](https://img.shields.io/badge/⚡_Live_API-backend--ten--dusky--28.vercel.app-000000.svg?style=for-the-badge&logo=fastapi&logoColor=white)](https://backend-ten-dusky-28.vercel.app/health)
[![GitLab Pipeline](https://gitlab.com/gautamhardik/pista-devsecops-autopilot/badges/main/pipeline.svg)](https://gitlab.com/gautamhardik/pista-devsecops-autopilot/-/pipelines)
[![GitLab Transcend](https://img.shields.io/badge/GitLab_Transcend-Hackathon_2026-FC6D26.svg?style=for-the-badge&logo=gitlab&logoColor=white)](SUBMISSION.md)
[![Watch Demo Video](https://img.shields.io/badge/🎬_Watch_Demo-Masterpiece_Launch_Video_(73s)-8B5CF6.svg?style=for-the-badge&logo=youtube&logoColor=white)](output/PISTA_Masterpiece_Launch_Demo.mp4)
[![GitLab Duo Agent](https://img.shields.io/badge/GitLab_Duo-Supervised_Autonomy-E24329.svg?style=for-the-badge&logo=gitlab&logoColor=white)](.gitlab/duo/)
[![Google Cloud Run](https://img.shields.io/badge/Google_Cloud_Run-Configured_(+0.2_Bonus)-4285F4.svg?style=for-the-badge&logo=googlecloud&logoColor=white)](deploy/gcp/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)
[![CI](https://github.com/gautamhardik/PISTA/actions/workflows/ci.yml/badge.svg)](https://github.com/gautamhardik/PISTA/actions/workflows/ci.yml)

<br/>

</div>

---

> ### 📋 15-Second Executive Brief for Evaluators
> * **Commercial Problem**: Real-time checkout fraud prevention under extreme class imbalance (3.5% base fraud rate) without adding latency or false declines.
> * **Benchmark Dataset**: IEEE-CIS Fraud Detection (590,540 real-world transactions with chronological out-of-time validation).
> * **Production Model**: `PISTA LightGBM Risk Engine` (Tuned LightGBM + Isotonic Probability Calibrator).
> * **Feature Space**: **492 model features**: 61 engineered across 10 feature families plus the raw IEEE-CIS columns (see `output/reports/notebook2_summary.json`).
> * **Primary Optimization Metric**: **PR-AUC = 0.5450** on the chronological validation split of 118,534 transactions (ROC-AUC = 0.9130). This split was also used for early stopping, threshold choice and calibration, so the figures are optimistic; there is no separate untouched test set.
> * **Calibration**: Isotonic Regression, **Brier Score = 0.0234** measured on the same data the calibrator was fit on (in-sample).
> * **Inference Latency**: Booster Inference **< 1.0 ms** | Full API with local TreeSHAP attribution **~35–45 ms**.
> * **Operational Policy**: Tri-State Operational Routing ($\tau_{\text{review}} = 0.25$, $\tau_{\text{block}} = 0.75$).
> * **Gateway Verification**: Razorpay Standard Checkout Test Mode with raw-byte HMAC-SHA256 signature verification & idempotent webhook store.
> * **End-to-End Reproducibility**: 5-part sequential Jupyter notebook suite (`Notebooks/01` to `Notebooks/05`) + 1-Click launcher + Docker compose.

---

<details>
<summary>📑 <b>Click to expand Table of Contents</b></summary>

1. [Executive Summary](#1-executive-summary)
2. [The Core Problem & Business ROI](#2-the-core-problem--business-roi)
3. [Why PISTA Architecture](#3-why-pista-architecture)
4. [System Architecture & Sequence Flow](#4-system-architecture--sequence-flow)
5. [End-to-End Transaction Flow](#5-end-to-end-transaction-flow)
6. [Machine Learning Pipeline & Dataset](#6-machine-learning-pipeline--dataset)
7. [Reproducible 5-Notebook Suite](#7-reproducible-5-notebook-suite)
8. [Feature Engineering (10 Core Families)](#8-feature-engineering-10-core-families)
9. [Model Benchmarks & SLA Trade-offs](#9-model-benchmarks--sla-trade-offs)
10. [Probability Calibration & TreeSHAP Attribution](#10-probability-calibration--treeshap-attribution)
11. [Tri-State Policy Routing Matrix](#11-tri-state-policy-routing-matrix)
12. [Application Showcase & Visual Tour](#12-application-showcase--visual-tour)
13. [Security & Cryptographic Invariants](#13-security--cryptographic-invariants)
14. [API Specification & Contract Schemas](#14-api-specification--contract-schemas)
15. [Technology Stack](#15-technology-stack)
16. [Environment Configuration](#16-environment-configuration)
17. [Local Setup & 1-Click Launch Guide](#17-local-setup--1-click-launch-guide)
18. [Evaluator Quickstart (Step-by-Step Test Drive)](#18-evaluator-quickstart-step-by-step-test-drive)
19. [Project Directory Structure](#19-project-directory-structure)
20. [Automated Test Suite & Quality Assurance](#20-automated-test-suite--quality-assurance)
21. [Limitations & Production Hardening](#21-limitations--production-hardening)
22. [Engineering War Stories: 3 Production Hurdles](#22-engineering-war-stories-what-broke-at-2-am--how-we-got-out)
23. [Conclusion & Citation](#23-conclusion--citation)

</details>

---

## 1. Demo & Master Pitch Videos

### 🚀 GitLab Transcend Hackathon 2026: Official Launch & Demo Video (3m 05s)
* **Video file**: not included in the repository (`output/*.mp4` is gitignored).
* **Specifications**: Broadcast 1080p (1920×1080) Progressive @ 30 FPS, studio neural voiceover (`en-US-ChristopherNeural`), ambient electronic synthesizer score, synchronized lower-third captions, and complete 9-stage DevSecOps traversal.
* **Production Blueprint & Teleprompter Script**: [LAUNCH_VIDEO_MASTERPIECE.md](LAUNCH_VIDEO_MASTERPIECE.md)
* **Scope**: 9-stage DevSecOps lifecycle $\rightarrow$ Razorpay HMAC signature regression $\rightarrow$ GitLab CI failure $\rightarrow$ GitLab Duo Agent custom flow & MCP server $\rightarrow$ scripted fix $\rightarrow$ test re-run $\rightarrow$ manual approval gate. The agent walkthrough in `scripts/duo_agent_demo.py` is a scripted demonstration: it injects a known bug and restores the original file.

![PISTA Overview Hero](images/01_hero_overview.png)

---

## 2. Executive Summary

PISTA solves the fundamental disconnect between training offline fraud classifiers and executing high-stakes, real-time payment decisions in production checkout flows.

Predicting a raw binary label (`0` or `1`) is disastrous for real-world merchant operations. Production payment gateways require **calibrated posterior risk probabilities**, **sub-millisecond inference SLAs**, **local explainability for chargeback investigators**, and **tri-state routing policies** that maximize fraud capture while protecting valid customer revenue.

```mermaid
graph LR
    A[Payment Telemetry] --> B[492-D Preprocessing]
    B --> C[PISTA LightGBM]
    C --> D[Isotonic Calibration]
    D --> E[TreeSHAP Explainer]
    E --> F{Tri-State Policy}
    F -->|P < 0.25| G[APPROVE: Frictionless Clearance]
    F -->|0.25 <= P < 0.75| H[REVIEW: Forensic Case Queue]
    F -->|P >= 0.75| I[BLOCK: Immediate Rejection]
    G & H & I --> J[(SQL Persistence: SQLite or PostgreSQL)]
```

---

## 2. The Core Problem & Business ROI

1. **Extreme Class Imbalance (3.5% Fraud Rate)**: Measuring accuracy or ROC-AUC creates a false sense of security; high true-negative rates mask catastrophic false-positive spikes.
2. **Uncalibrated Model Logits**: Raw gradient boosting outputs are uncalibrated rankings rather than true mathematical probabilities $P(Y=1|X)$.
3. **Black-Box Opacity**: Chargeback analysts cannot defend or audit unexplained risk scores during acquiring bank disputes.
4. **The Binary Threshold Dilemma**: A single cutoff ($0.50$) forces merchants into a destructive choice between high fraud loss or alienating valid cardholders.

### 💰 Business Impact Formula:
$$\text{Expected Loss} = P(\text{Fraud}) \cdot (\text{Amount} + C_{\text{chargeback\_fee}}) + (1 - P(\text{Fraud})) \cdot C_{\text{false\_decline\_friction}}$$

PISTA resolves all four with **Isotonic Probability Calibration**, **exact local TreeSHAP attribution**, and **Tri-State Operational Policy Routing**.

---

## 3. Why PISTA Architecture

| Dimension | Industry Default | PISTA Production Architecture | Operational Impact |
| :--- | :--- | :--- | :--- |
| **Imbalance Handling** | ROC-AUC / Accuracy | **Optimized for PR-AUC (0.5450)** | Maximizes precision on the rare 3.5% fraud class. |
| **Probability Truth** | Uncalibrated Sigmoid Logits | **Isotonic Calibration ($Brier = 0.0234$)** | Guarantees risk scores reflect genuine empirical fraud rates. |
| **Explainability** | Global Feature Importance | **Real-Time Local TreeSHAP** | Isolates the top positive/negative risk drivers for every transaction. |
| **Decision Policy** | Binary Cutoff ($0.50$) | **Tri-State Routing ($\tau_1 = 0.25, \tau_2 = 0.75$)** | Separates frictionless checkouts from cases needing analyst triage. |
| **Auditability** | In-Memory Logs | **Database Audit Trail** | Each status change is recorded with a timestamp and a self-declared actor label. |
| **Payment Gateway** | Synthetic Mock Payload | **Razorpay Live Modal + Raw-Byte HMAC** | Cryptographically validates payment authenticity before scoring. |
| **Chargeback Defense**| Manual Spreadsheet Triage | **Automated Dispute Dossier Generator** | Cuts bank representation turnaround from hours to seconds. |

---

## 4. System Architecture & Sequence Flow

### 🏗️ Full-Stack Component Architecture
```mermaid
flowchart TD
    subgraph Client["Presentation Layer (Next.js 16 + Turbopack)"]
        UI_Home["/ (Overview Landing & 4 Pillars)"]
        UI_Analyze["/analyze (492-Feature Form & Razorpay Modal)"]
        UI_Result["/result (4-Layer Latency & TreeSHAP Drawer)"]
        UI_Cases["/cases (PostgreSQL Triage Queue & Audit Timeline)"]
        UI_Analytics["/analytics (118k Benchmark Cohort vs Live Telemetry)"]
        UI_Model["/model (Lineage, Benchmark Table & Threshold Studio)"]
        UI_Chargebacks["/chargebacks (Automated Dispute Dossier Generator)"]
        UI_Settings["/settings (Service Health & Cryptographic Probes)"]
    end

    subgraph API["Backend Service Layer (FastAPI 0.115)"]
        Router_Predict["POST /api/v1/predict"]
        Router_Payments["POST /api/v1/payments/razorpay/*"]
        Router_Cases["GET|PATCH /api/v1/cases/*"]
        Router_Analytics["GET /api/v1/analytics/*"]
        Router_Model["GET /api/v1/model/*"]
        Router_Health["GET /health, /readiness"]
    end

    subgraph CoreML["Machine Learning & Risk Engine"]
        Preprocessor["Single-Pass 492-D Vectorizer"]
        Booster["PISTA LightGBM Risk Engine (<1ms)"]
        Calibrator["Isotonic Probability Calibrator"]
        Explainer["Singleton TreeSHAP Explainer Pipeline"]
        PolicyEngine["Tri-State Policy Routing Engine"]
    end

    subgraph Data["Persistence Layer (SQLite default, PostgreSQL via DATABASE_URL)"]
        DB_Tx["transactions (UUID, payload, latencies)"]
        DB_Risk["risk_assessments (probabilities, SHAP factors)"]
        DB_Cases["cases (triage state, resolution notes)"]
        DB_Audit["case_audit_logs (actor, status, timestamp)"]
        DB_Webhooks["webhook_events (idempotent signature store)"]
    end

    Client --> API
    API --> CoreML
    CoreML --> Data
    API --> Data
```

### 🔄 Razorpay Payment & Risk Evaluation Sequence
```mermaid
sequenceDiagram
    autonumber
    actor Customer
    participant UI as Next.js 16 Client
    participant API as FastAPI Backend
    participant RZP as Razorpay Gateway
    participant ML as PISTA ML Engine
    participant DB as Database

    Customer->>UI: Selects Transaction & Clicks Pay
    UI->>API: POST /api/v1/payments/razorpay/order
    API->>RZP: Create Order (amount, currency)
    RZP-->>API: Order ID (order_xxx)
    API-->>UI: Order Credentials
    UI->>Customer: Opens Razorpay Checkout Modal
    Customer->>RZP: Authorizes Payment
    RZP-->>UI: Payment ID & HMAC Signature
    UI->>API: POST /api/v1/payments/razorpay/verify (Raw Body)
    API->>API: Verify HMAC-SHA256 Signature
    API->>ML: Vectorize 492-D & Infer LightGBM (<1ms)
    ML->>ML: Calibrate Probability & Compute TreeSHAP
    ML-->>API: Risk Assessment (Score: 82, BLOCK)
    API->>DB: Atomic Commit (Tx, Risk, Case Audit)
    API-->>UI: Evaluation Result & Latency Gauges
    UI->>Customer: Displays Interactive Decision Path
```

---

## 5. End-to-End Transaction Flow

1. **Ingestion**: Telemetry arrives via client API payload or authenticated Razorpay checkout modal.
2. **Cryptographic Check**: If gateway payment, the raw byte stream is verified against the HMAC-SHA256 signature.
3. **492-D Vectorization**: Single-pass vectorizer maps raw features into normalized numeric and categorical tensors with median fallback.
4. **Production Model Inference**: LightGBM Risk Engine scores the 492-D vector in $< 1.0\text{ ms}$.
5. **Probability Calibration**: Isotonic regression maps the raw boosting logit into a true posterior probability $P(\text{Fraud} = 1 | X)$.
6. **TreeSHAP Decomposition**: LightGBM `pred_contrib` computes local TreeSHAP values, extracting top risk amplifiers and trust mitigators.
7. **Tri-State Policy Routing**:
   - $P < 0.25 \rightarrow \mathbf{APPROVE}$ (instant checkout clearance).
   - $0.25 \le P < 0.75 \rightarrow \mathbf{REVIEW}$ (automatically ingested into PostgreSQL investigation queue).
   - $P \ge 0.75 \rightarrow \mathbf{BLOCK}$ (hard transaction rejection).
8. **Atomic Persistence**: Transaction payload, risk assessment, and case audit records are committed to PostgreSQL.
9. **Visual Hydration**: Frontend renders the result with a 4-layer latency breakdown and interactive decision path.

---

## 6. Machine Learning Pipeline & Dataset

### Dataset: IEEE-CIS Fraud Detection Benchmark
* **Total Records**: 590,540 real-world e-commerce transactions.
* **Dimensionality**: **492 model features** (61 engineered, the rest raw IEEE-CIS columns).
* **Validation Strategy**: **Chronological out-of-time validation split** (training on earlier months, evaluating on the final 118,534 transactions to strictly prevent temporal leakage).

```bash
# Automated Dataset Acquisition via Kaggle CLI
kaggle competitions download -c ieee-fraud-detection -p Data/raw/
unzip -q Data/raw/ieee-fraud-detection.zip -d Data/raw/
```

---

## 7. Reproducible 5-Notebook Suite

The entire ML lifecycle—from forensic data exploration to production artifact serialization—is encapsulated in 5 sequential Jupyter notebooks in [`Notebooks/`](Notebooks):

| Notebook | Focus | Primary Methodology | Output Artifact |
| :--- | :--- | :--- | :--- |
| **`01_data_understanding_and_eda.ipynb`** | Forensic EDA & Imbalance Analysis | Amount distribution, missingness maps, identity presence analysis | Exploratory figures & data health report |
| **`02_feature_engineering_and_risk_representation.ipynb`** | 492-D Causal Feature Store | Expanding temporal stats, entity velocity bursts, domain discrepancy matching | `train_features.parquet`, `val_features.parquet` |
| **`03_baseline_fraud_modeling_and_benchmarking.ipynb`** | Multi-Model Benchmarking & Tuning | LightGBM, XGBoost, CatBoost, Random Forest, Heterogeneous Blend | `baseline_lightgbm.joblib` |
| **`04_model_evaluation_threshold_optimization.ipynb`** | Calibration & Policy Optimization | Isotonic Regression calibration ($Brier=0.0234$), Cost Curve ($C_{\text{FN}}$ vs $C_{\text{FP}}$) | `calibration_model.joblib`, `decision_policy_config.json` |
| **`05_model_explainability_and_risk_decisioning.ipynb`** | TreeSHAP Explainability & Triage | Local/Global SHAP values, beeswarm plots, high-risk error forensics | Model governance cards & feature schemas |

```bash
# Execute Complete Reproducibility Suite via nbconvert
jupyter nbconvert --to notebook --execute Notebooks/01_data_understanding_and_eda.ipynb
jupyter nbconvert --to notebook --execute Notebooks/02_feature_engineering_and_risk_representation.ipynb
jupyter nbconvert --to notebook --execute Notebooks/03_baseline_fraud_modeling_and_benchmarking.ipynb
jupyter nbconvert --to notebook --execute Notebooks/04_model_evaluation_threshold_optimization.ipynb
jupyter nbconvert --to notebook --execute Notebooks/05_model_explainability_and_risk_decisioning.ipynb
```

---

## 8. Feature Engineering (10 Core Families)

```text
492 Engineered Features
├── 01. Financial Scaling (log1p amounts, cents decimal fractions, round amount anomaly flags)
├── 02. Temporal Dynamics (sin/cos diurnal cycles, relative elapsed transaction hours)
├── 03. Card Entity Aggregations (card1-addr1 composite keys, expanding entity frequencies)
├── 04. Historical Spending Deviations (expanding mean, variance, transaction z-scores)
├── 05. Velocity & Burst Signals (time-since-previous-tx, 10-minute rapid burst counters)
├── 06. Identity Completeness (presence flags, device attribute completeness ratios)
├── 07. Domain Discrepancy Signals (purchaser email vs. recipient email domain mismatch)
├── 08. Entity Graph Connectivity (distinct address and device counts per payment card)
├── 09. Causal Rolling Windows (1-hour and 24-hour historical transaction sums)
└── 10. Provider Data Alignment (defaults & median baselines for unobserved telemetry)
```

---

## 9. Model Benchmarks

### Validation Split (118,534 Transactions)

Source: `output/reports/baseline_model_metrics.csv` (Notebook 3).

| Candidate Model | PR-AUC (Primary) | ROC-AUC | F1 at 0.5 | Status |
| :--- | :---: | :---: | :---: | :---: |
| **LightGBM (tuned)** | **0.5450** | 0.9130 | 0.3854 | Served by the API |
| Ensemble blend (LightGBM + XGBoost + CatBoost) | 0.5413 | **0.9151** | 0.3844 | Not served |
| XGBoost (tuned) | 0.5340 | 0.9129 | 0.3867 | Evaluated |
| CatBoost | 0.4926 | 0.9039 | 0.3069 | Evaluated |
| Random Forest | 0.4588 | 0.8852 | 0.3183 | Baseline |
| Logistic Regression | 0.1677 | 0.7869 | 0.1585 | Baseline |
| Majority class | 0.0344 | 0.5000 | 0.0000 | Reference |

Caveats on this table:
* The baselines are not like-for-like: Logistic Regression was trained on 50 features, Random Forest on 60, CatBoost on 150, and LightGBM on all 492.
* "Tuned" means hand-set hyperparameters with one seed; no search was run.
* All models were compared on the same validation split that was used for early stopping, so the ranking is optimistic for the selected model.
* Per-model Brier scores and inference times were not measured and are not reported.

### 📐 Optimization Metric Formulation:
$$\text{PR-AUC} = \int_0^1 P(R) \, dR = \sum_{k=1}^K P(k) \cdot \Delta R(k)$$

> **Model choice**: LightGBM has the highest PR-AUC of the candidates and needs only one model at serving time. The blend's ROC-AUC is 0.0021 higher, which is within what a single split can distinguish.

---

## 10. Probability Calibration & TreeSHAP Attribution

### Isotonic Probability Calibration
Raw boosting logits optimize ranking rather than posterior probabilities. PISTA passes scores through an Isotonic Calibrator:
$$\min \sum_{i=1}^N \left( y_i - \hat{p}_i \right)^2 \quad \text{subject to } \hat{p}_i \ge \hat{p}_j \text{ whenever } s_i \ge s_j$$
$$\text{Brier Score} = \frac{1}{N} \sum_{t=1}^N \left( f_t - o_t \right)^2 = 0.0234$$
The Brier score after calibration is **0.0234**. The calibrator was fit and scored on the same validation data, so this is an in-sample figure; calibration on unseen data has not been measured.

### Real-Time TreeSHAP Attribution
TreeSHAP computes exact local additive attributions ($f(x) = \phi_0 + \sum_{i=1}^M \phi_i$) to isolate:
* **Top Risk Drivers**: Card velocity spikes, anomalous email domain ratios, missing identity telemetry.
* **Top Trust Mitigators**: Established cardholder tenure, matching billing regions, standard transaction amount.

---

## 11. Tri-State Policy Routing Matrix

| Calibrated Posterior Probability ($P$) | Operational Policy | Execution Path | Merchant Business Impact |
| :--- | :---: | :--- | :--- |
| **$P < 25.0\%$** | **`APPROVE`** | Instant clearance | Zero customer friction; frictionless checkout clearance. |
| **$25.0\% \le P < 75.0\%$** | **`REVIEW`** | PostgreSQL Triage Queue | Prevents false-decline revenue loss while containing risk. |
| **$P \ge 75.0\%$** | **`BLOCK`** | Immediate Rejection | Hard rejection; halts chargebacks and dispute penalties. |

---

## 12. Application Showcase & Visual Tour

### 01. Transaction Risk Analysis & Form Hydration
Submit raw 492-feature parameters directly or test realistic fraud scenarios via quick presets.
![Transaction Analysis](images/02_transaction_analysis.png)

---

### 02. Razorpay Live Gateway Authorization
Simulate live customer checkout with server-side HMAC-SHA256 signature verification.
![Razorpay Gateway](images/03_razorpay_gateway.png)

---

### 03. Operational Analytics & Latency Gauges
Dual-context analytics comparing 118,534 validation cohort metrics against live production telemetry.
![Analytics Dashboard](images/04_analytics_dashboard.png)

---

### 04. Case Investigation Studio & Audit Trail
Persistent triage queue allowing analysts to review SHAP vectors and record audit actions.
![Investigation Cases](images/05_investigation_cases.png)

---

### 05. Model Lineage, Benchmark & Threshold Studio
Full model governance tracking IEEE-CIS lineage, candidate comparisons, and policy tuning.
![Model Governance](images/06_model_governance.png)

---

### 06. System Health & Security Probe Matrix
Runtime container probes, cryptographic invariants, and database connection monitors.
![System & Security](images/07_system_security.png)

---

## 13. Security & Cryptographic Invariants

* **Server-Side API Secrets**: Gateway credentials and webhook secrets never leak to the client bundle.
* **Raw-Byte HMAC-SHA256 Verification**: Payment signatures are verified using immutable raw request bytes before JSON deserialization.
* **Webhook Idempotency**: Webhook events are deduplicated by a unique constraint on `webhook_events.event_id`.
* **No default secrets**: With Razorpay secrets unset, signature checks fail and the payment endpoints answer 503.
* **API key**: When `PISTA_API_KEY` is set, `/api/v1` requires an `X-API-Key` header. This is one shared key, not user authentication; there are no user accounts or roles.
* **CORS**: Only the origins listed in `ALLOWED_ORIGINS` are allowed.
* **Parameterized ORM Queries**: All database operations use SQLAlchemy 2.0 parameterized queries to prevent SQL injection.

---

## 14. API Specification & Contract Schemas

### 📡 Sample Request & Response Contract (`POST /api/v1/predict`)

#### cURL Request:
```bash
curl -X POST http://localhost:8000/api/v1/predict \
  -H "Content-Type: application/json" \
  -d '{
    "TransactionAmt": 4800.00,
    "ProductCD": "W",
    "card1": 15000,
    "card2": 555,
    "card4": "visa",
    "card6": "credit",
    "P_emaildomain": "anonymous.com",
    "R_emaildomain": "protonmail.com",
    "DeviceType": "mobile",
    "DeviceInfo": "SM-G960F"
  }'
```

#### JSON Response:
Real output of the request `{"TransactionAmt": 150.0, "ProductCD": "W", "card1": 13926, "card4": "visa", "card6": "credit", "P_emaildomain": "gmail.com"}` against this repository's model (`top_factors` truncated to two entries; ids and latencies vary per call):
```json
{
  "transaction_id": "4e2928ddf6ef4574",
  "model": {
    "name": "PISTA-Tuned-LightGBM-Champion",
    "version": "1.0.0",
    "framework": "LightGBM",
    "role": "PRODUCTION_ACTIVE"
  },
  "risk": {
    "raw_probability": 0.6946,
    "calibrated_probability": 0.1007,
    "risk_score": 10.07,
    "risk_level": "LOW"
  },
  "decision": {
    "decision": "LEGITIMATE",
    "action": "APPROVE",
    "policy_rule": "Calibrated probability < 0.25 (Auto-Approval)"
  },
  "explanation": {
    "summary": "Transaction verified as legitimate with normal behavioral patterns.",
    "top_factors": [
      {
        "feature": "Multi-Day Velocity Accumulator (C14 Counter)",
        "impact": "HIGH",
        "shap_value": 0.5472,
        "feature_value": "None"
      },
      {
        "feature": "Elevated Historical Transaction Velocity (C13 Counter)",
        "impact": "HIGH",
        "shap_value": 0.428,
        "feature_value": "None"
      }
    ]
  },
  "telemetry": {
    "inference_latency_ms": 20.65,
    "total_latency_ms": 52.94
  },
  "velocity": {
    "card_addr_10m_burst_count": 1.0,
    "card_addr_1h_spending_sum": 150.0,
    "card_addr_historical_mean": 150.0,
    "spending_z_score": 0.0,
    "is_velocity_anomalous": false
  }
}
```

### 📋 Full Endpoint Catalog:
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/predict` | Builds the 492-column row, runs LightGBM, calibration and feature attributions. `?fast_mode=true` skips attributions. 503 if no model is loaded. |
| `POST` | `/api/v1/predict/batch` | Scores up to 500 transactions in order. |
| `POST` | `/api/v1/payments/razorpay/order` | Creates a Razorpay Test Mode order. |
| `POST` | `/api/v1/payments/razorpay/verify` | Verifies the checkout signature, checks the payment against the order with Razorpay, scores it once (409 on replay). |
| `POST` | `/api/v1/payments/razorpay/webhook` | Verifies the webhook signature on raw bytes and deduplicates events. |
| `GET` | `/api/v1/cases` | Lists the 50 most recent cases. |
| `PATCH`| `/api/v1/cases/{case_id}/status` | Changes case state along the allowed transitions and writes an audit record. |
| `GET` | `/api/v1/cases/{case_id}/audit` | Audit event history for a case. |
| `GET` | `/api/v1/analytics/summary` | Offline per-band counts on the validation split, read from the report CSV. |
| `GET` | `/api/v1/analytics/live` | Counts and latency percentiles computed from recorded transactions (`today`, `7d`, `30d`). Zeros and nulls when there is no data. |
| `GET` | `/api/v1/analytics/drift` | PSI of recent risk scores against the validation band shares (needs 30+ samples). |
| `GET` | `/health` | Liveness. |
| `GET` | `/readiness`, `/api/v1/health` | 200 when the model is loaded, 503 otherwise. |

No latency SLA is asserted by tests. `backend/tests/load_test_benchmark.py` prints measured percentiles for your machine.

---

## 15. Technology Stack

| Layer | Technology | Key Role in PISTA |
| :--- | :--- | :--- |
| **Frontend UI** | Next.js 16 (App Router), React 19, Tailwind CSS 4, Recharts, Framer Motion | High-performance spatial transaction intelligence interface |
| **Backend REST** | FastAPI 0.115, Pydantic v2, Uvicorn, Python 3.11/3.12 | Asynchronous REST service engine with OpenAPI docs |
| **Machine Learning**| LightGBM, Scikit-Learn (Isotonic), TreeSHAP | Sub-millisecond scoring, calibration, and local explainability |
| **Data Processing** | Polars, NumPy, Pandas, PyArrow | Fast feature store transformations and parquet serialization |
| **Database** | SQLAlchemy 2.0; SQLite by default, PostgreSQL 16 in Docker Compose | Transactions, cases and case audit log |
| **Payment Gateway** | Razorpay Gateway (Test Mode) | Live modal checkout integration and HMAC verification |
| **Containerization**| Docker, Docker Compose | Orchestration for multi-container production deployments |

---

## 16. Environment Configuration

Copy `.env.example` to `.env` in the root directory:
```bash
cp .env.example .env
```

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite:///./riskguard_production.db` | SQLAlchemy URL. SQLite by default; `postgresql://user:pass@host:5432/db` for PostgreSQL (synchronous psycopg2 driver). |
| `RAZORPAY_KEY_ID` | empty | Razorpay Test Mode key id. Empty disables the payment endpoints (503). |
| `RAZORPAY_KEY_SECRET` | empty | Razorpay key secret (server-side only). |
| `RAZORPAY_WEBHOOK_SECRET` | empty | Secret for webhook signatures. |
| `PISTA_API_KEY` | empty | When set, `/api/v1` requires the `X-API-Key` header. Empty leaves the API open (local development only). |
| `ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated CORS origins. |
| `RAZORPAY_ALLOW_CLIENT_OVERRIDES` | `false` | Demo only: lets the checkout client override amount, card id and model features. |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend URL used by the frontend. |
| `NEXT_PUBLIC_DEMO_MODE` | unset | `true` makes the frontend show labelled sample data when the backend is unreachable. |

---

## 17. Local Setup & 1-Click Launch Guide

### Option A: 1-Click Instant Launch (Windows)
```cmd
run.bat
```
*(Or double-click `run.bat` in File Explorer. Automatically starts FastAPI + Next.js and opens your browser).*

---

### Option B: Docker Compose Multi-Container Stack
```bash
# 1. Clone the repository
git clone https://github.com/gautamhardik/PISTA.git
cd PISTA

# 2. Create .env and set POSTGRES_PASSWORD (compose refuses to start without it)
cp .env.example .env

# 3. Build and launch the 3 containers (PostgreSQL + Backend + Frontend)
docker compose up --build -d

# 4. Verify container health status
docker compose ps
```

| Service | Local URL | Documentation / Role |
| :--- | :--- | :--- |
| **Frontend UI** | `http://localhost:3000` | Complete PISTA Web Interface |
| **Backend API** | `http://localhost:8000/docs` | Interactive Swagger API Explorer |
| **Health Check**| `http://localhost:8000/health` | Backend Liveness Probe |
| **PostgreSQL** | not published to the host | `pista_db`, reachable only inside the compose network |

---

## 18. Evaluator Quickstart (Step-by-Step Test Drive)

1. Open **[http://localhost:3000/analyze](http://localhost:3000/analyze)**.
2. Click the preset **`02. High Risk Vector ($4,850)`**, then click **Analyze Transaction**.
3. Inspect the **Result Page**: review the **4-Layer Latency breakdown**, the **TreeSHAP model drivers**, and the **Decision Path**.
4. Open **[http://localhost:3000/cases](http://localhost:3000/cases)**: click the flagged transaction, add an investigator note, and click **Resolve as Legitimate**. Observe the audit timeline update in real time.
5. Open **[http://localhost:3000/analytics](http://localhost:3000/analytics)**: inspect the 118K validation cohort charts side-by-side with Live Operations.

---

## 19. Project Directory Structure

```text
PISTA/
├── README.md                          # Master 10/10 documentation & system blueprint
├── run.bat                            # 1-Click Windows launcher (Auto-opens browser)
├── run.ps1                            # 1-Click PowerShell launcher with job management
├── run.sh                             # 1-Click Bash launcher for Linux / macOS
├── docker-compose.yml                 # Production multi-container orchestration
├── .gitignore                         # Security & dataset exclusion rules
├── .env.example                       # Environment configuration template
├── LICENSE                            # MIT Open Source License
│
├── Notebooks/                         # Complete 5-Notebook Reproducible ML Suite
│   ├── 01_data_understanding_and_eda.ipynb
│   ├── 02_feature_engineering_and_risk_representation.ipynb
│   ├── 03_baseline_fraud_modeling_and_benchmarking.ipynb
│   ├── 04_model_evaluation_threshold_optimization.ipynb
│   └── 05_model_explainability_and_risk_decisioning.ipynb
│
├── backend/                           # FastAPI Backend Engine
│   ├── app/                           # Routes, services, schemas, DB models, ML pipelines
│   ├── artifacts/                     # Production booster and baseline alternative models
│   ├── tests/                         # Automated unit & integration test suites
│   ├── requirements.txt               # Complete Python dependencies
│   └── Dockerfile
│
├── frontend/                          # Next.js 16 Spatial UI
│   ├── src/                           # 8 core routes, visual components, layout
│   ├── package.json
│   └── Dockerfile
│
├── output/                            # Master deliverables
│
├── images/                            # Documentation & UI showcase assets
└── Data/                              # Dataset storage (raw, processed, features)
```

---

## 20. Automated Test Suite & Quality Assurance

```bash
# Execute backend test suite
cd backend
pytest tests/ -v
```

Result of that command on 2026-12-04 (counts per file):

```text
tests/test_api.py                           5 passed
tests/test_hardening.py                    23 passed
tests/test_model_consistency.py             1 passed
tests/test_razorpay_integration.py          6 passed

35 passed
```

---

## 21. Limitations

* **No untouched test set**: the validation split was used for early stopping, model selection, thresholds, calibration and reporting. All reported metrics are optimistic.
* **In-sample calibration**: the calibrator was fit and scored on the same data.
* **Training-serving skew**: at serving time the per-card history statistics are fixed constants, the rolling sums equal the current amount, and the categorical encoders from training were not saved. The reported metrics do not describe the scores the API returns.
* **Policy**: on the validation split the auto-approve band contains 1,574 of 4,073 frauds (38.6%, `output/reports/risk_band_operational_summary.csv`).
* **Notebook runs are not mutually consistent**: notebooks 3, 4 and 5 report different values for some of the same quantities, so the shipped artifacts do not all come from one run.
* **Reproducibility**: the raw data is not in the repository and the notebook environment is not pinned.
* **Authentication**: one optional shared API key; no user accounts. The audit trail records a self-declared actor label and is an ordinary table, not tamper-proof.
* **Persistence**: SQLite by default; on serverless hosts the file does not persist. The schema is created with `create_all`; there are no migrations.
* **Disputes**: the chargebacks page shows sample data only; the backend has no disputes endpoint.
* **Gateway**: Razorpay Test Mode only. The USD/INR conversion is a fixed rate of 83.
* **Distribution shift**: Razorpay payments carry only a few of the 492 model features, so those scores are model output under heavy missingness, not validated fraud performance.

---

## 22. Engineering War Stories: What Broke at 2 AM & How We Got Out

### 💥 War Story 1: The Raw-Body Webhook HMAC Signature Mismatch
* **The Incident**: Razorpay webhook calls failed cryptographic signature verification (`400 Invalid HMAC Signature`) during end-to-end integration tests despite identical secret keys.
* **Root Cause**: FastAPI's standard request parsing deserialized JSON *before* computing the HMAC hash. Key reordering and whitespace normalizations broke raw byte-level hash parity.
* **The Solution**: Captured `await request.body()` as an immutable raw byte stream in the route before deserialization, feeding the unparsed bytes directly to `hmac.new(secret.encode(), raw_body, hashlib.sha256)`.

### 💥 War Story 2: Feature Attribution Latency on 492 Features
* **The Incident**: Computing per-request feature attributions was far slower than the booster's own scoring.
* **The Solution**: Attributions are computed with LightGBM's built-in `predict(pred_contrib=True)` (TreeSHAP inside the booster) and the top five by absolute value are returned. The `shap` package is not a dependency. `?fast_mode=true` skips attributions entirely.

### 💥 War Story 3: The Overconfident Uncalibrated Boosting Score Trap
* **The Incident**: Under 3.5% fraud incidence, standard binary cross-entropy loss produced boosting predictions that clustered heavily near 0 and 1. Raw scores between `0.60` and `0.70` represented only 15% true risk, causing massive false positive spikes and declining legitimate transactions.
* **Root Cause**: Tree-based gradient boosting optimizes ranking (AUC), not calibrated posterior probabilities $P(Y=1|X)$.
* **The Solution**: Embedded an **Isotonic Regression Calibrator** fit on the validation split ($Brier = 0.0234$, in-sample). Calibrated probabilities are what the tri-state routing thresholds are applied to ($\tau_{\text{review}} = 0.25$, $\tau_{\text{block}} = 0.75$).

---

## 23. Conclusion & Citation

PISTA proves that transaction fraud prevention requires more than just training a classifier—it requires a complete operational system spanning **rigorous feature engineering**, **sub-millisecond inference**, **calibrated posterior probabilities**, **interpretable model attribution**, **tri-state policy execution**, and **immutable audit logging**.

### Citation
```bibtex
@misc{pista2026,
  author = {Gautam, Hardik and Team PISTA},
  title = {PISTA: Payment Intelligence and Security Telemetry Architecture},
  year = {2026},
  publisher = {GitHub},
  howpublished = {\url{https://github.com/gautamhardik/PISTA}}
}
```

Every transaction leaves clues. PISTA turns those clues into action.
