# Architecture

Cascade AI has two entry points: the self-contained dashboard (server.py) and the authenticated enterprise API (api.py). The dashboard is a standalone demonstration. The API is the service boundary for enterprise integration tests.

```mermaid
flowchart LR
  C[External event producer] --> API[FastAPI]
  U[Analyst / approver] --> API
  API --> DB[(SQLite topology, events, accounts, approvals)]
  API --> G[Dependency simulator]
  API --> O[Budget-constrained optimization]
  API --> P[Parallel uncertainty analysis]
  O --> G
  P --> G
  F[Synthetic forecast experiment] --> E[Held-out evaluation]
```

## Data and execution

- Nodes represent operational processes with an hourly financial exposure.
- Directed edges carry transmission strength and a minimum delay. The event-driven simulator propagates maximum severity; repeated improvements are bounded by the horizon.
- SQLite persists topology, event history, accounts, hashed expiring session tokens and approval records. Event IDs enforce idempotent replay and conflicting duplicate payloads are rejected.
- The greedy optimizer recomputes marginal loss reduction after each accepted candidate. It respects one total budget, and compares net reduction after intervention cost.
- Uncertainty analysis runs deterministic seeded Monte Carlo perturbations across independent processes. Percentiles describe the specified hypothetical distribution.
- Login uses PBKDF2 and expiring bearer tokens. Analyst and approver roles separate planning from approval.
- Approvals record the selected counterfactual plan. There are no connectors that execute enterprise actions.

## Evaluation boundaries

The forecast experiment uses generated observations with a known probabilistic data-generating process. A chronological 80/20 split evaluates logistic regression against a constant-rate baseline; it is currently an independent experiment. Source telemetry, live feature extraction, calibrated real-world probabilities, distributed deployment and production security hardening require further engineering and representative data.

## Scale measurements

Local five-trial benchmark: 100,000 nodes, 99,999 edges, all 100,000 affected, median 892.52 ms. This exercises one synthetic tree propagation, and does not measure concurrent API throughput, optimization on 100,000 nodes, or production availability.

Forecast evaluation on 12,000 generated observations: 9,600 training, 2,400 held-out. ROC-AUC 0.6483, average precision 0.6137, Brier score 0.2318 versus baseline 0.2488. These results quantify behavior on the synthetic generator.
