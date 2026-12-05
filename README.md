# NetFlow
The fastest payment is the one you no longer need to make.
Solana — Money That Moves. Multilateral invoice netting for consenting businesses, followed by actual authorized devnet token settlement. No real money. Detailed official Solana requirements must be checked by owner of #2.
## Quick start
See [setup](docs/SETUP.md). Copy .env.example to .env and run docker compose up --build. Add --profile automation for n8n (before up). Frontend http://localhost:5173; API http://localhost:8000/docs; n8n http://localhost:5678.
## Docs
[Project](docs/PROJECT.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Finance](docs/FINANCE.md) · [Solana](docs/SOLANA.md) · [Team](docs/TEAM.md) · [Plan](docs/PLAN.md) · [Setup](docs/SETUP.md) · [Integrations](docs/INTEGRATIONS.md) · [Agent rules](AGENTS.md) · [Contributing](CONTRIBUTING.md) · [Board](https://github.com/Prittstick22/NetFlow/issues/1).
## Work order
MVP issues #2–5, #8–16 and #20 (William's fixtures first); #5 is the final gate. Features #6–7 and #17–19 only after all MVP tickets close. Submission is mandatory regardless of features.
## Finance implementation
The deterministic finance engine is in [backend/app/finance/calculator.py](backend/app/finance/calculator.py). It accepts integer USD cents, validates invoice identity and amounts, calculates conserved participant balances, and produces reproducible net transfers. Synthetic demo inputs and expected results are tracked in [backend/tests/fixtures/](backend/tests/fixtures). Run the backend suite with `docker compose exec backend python -m pytest -q` or, from `backend/`, `python -m pytest -q` when the Python dependencies are installed.
## Disclosure
NetFlow repository created during the event after pivoting from AgentVault. Pre-event work included concept brainstorming and generic infrastructure in AgentVault. This repository uses similar generic infrastructure; disclose any actual reused code and pre-event work accurately. The finance calculations, plan API, approval flow, and devnet settlement adapter are implemented. Settlement is not confirmed until an authorized devnet transaction is observed on chain. Do not claim successful settlement until confirmed.

## Active build
See docs/PLAN.md for the 12:28–14:00 timebox and docs/ARCHITECTURE.md for Mermaid diagrams. Merge main documentation into your branch without discarding active work.
