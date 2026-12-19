# Cascade AI

A local operational resilience research prototype that models delayed failure propagation across an enterprise dependency graph and evaluates budget-constrained recovery scenarios.

## Run

Requires Python 3.10+ and no third-party dependencies.

```sh
python server.py
```

Open http://127.0.0.1:8765. Select a disruption, set severity, horizon and budget, run the simulation and approve a counterfactual scenario. Approvals are recorded locally in SQLite.

## Model

Nodes encode hourly financial exposure. Directed dependencies have transmission weights in [0, 1] and integer hour delays. Each step propagates the maximum incoming disruption; exposures remain active over the horizon. Candidate interventions reduce a node's incoming signal by 75%. Options are ranked by modeled avoided loss minus fixed intervention cost. The graph supports cycles using improving severity updates and a finite horizon.

The example uses synthetic manufacturing data. This is a deterministic simulation research prototype; it does not establish causal relationships, train a predictive ML model, integrate live enterprise systems or initiate external actions. Assumptions require validation with real operational data before business use.

## Verification

```sh
python -m unittest -v
python benchmark.py
```

Eight unit tests cover delays, financial impact, cycles, convergent dependencies, mitigation, validation and budget ranking. A five-trial synthetic benchmark exercised 10,000 nodes and 9,999 edges; results vary by hardware. The API serves graph metadata, simulation, counterfactual approvals and an audit log.

## Enterprise API (v2)

Install dependencies and create accounts locally:

```sh
pip install -r requirements.txt
python manage.py analyst analyst
python manage.py approver approver
uvicorn api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs to explore the API. POST `/v2/login` returns a one-hour bearer token. Use the token in the Authorization header. Analyst accounts can inspect topology, ingest and query events, run optimization and uncertainty analysis. Approver accounts can also record plans and inspect the approval log.

A Dockerfile is included for the enterprise API. Mount a writable volume at `/data` for persistence. See [Architecture](ARCHITECTURE.md) for data model, evaluation results, and limitations. Run `python forecast.py` for the synthetic ML experiment, and `python -m unittest discover -v` for 17 unit and API integration tests.
