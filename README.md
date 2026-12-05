# Judges: [Run the working NetFlow demo](docs/JUDGES.md)

# DEMO-ONLY SCOPE FREEZE — 5 December 2026
Build and test ONLY the single hackathon workflow: load the three-company synthetic invoice fixture → compute live deterministic netting → show before/after graph and metrics → review exact recipients and amounts → explicit demo consent → actual Solana devnet settlement with preconfigured authorized wallets → confirmed explorer links. Use the small $25 gross / $3 net test-token case (88% gross volume reduction). Keep basic invalid-input and duplicate/retry protection; show one failure or second case briefly. No hardcoded results or fabricated signatures. No n8n, ElevenLabs, Gemini, FX/multiple currencies, production authentication, report exports or extra features. Do not start new development beyond demo-critical fixes and presentation polish. Stop coding when reliable; freeze by 14:00, record human-narrated demo by 14:30, submit before 15:00. Disclose prototype limitations and omitted integrations in README. This scope overrides earlier feature plans.

---

# NetFlow
The fastest payment is the one you no longer need to make.
Solana — Money That Moves. Multilateral invoice netting for consenting businesses, followed by actual authorized devnet token settlement. No real money. Detailed official Solana requirements must be checked by owner of #2.
## Quick start
See [setup](docs/SETUP.md). Copy .env.example to .env and run docker compose up --build. Add --profile automation for n8n (before up). Frontend http://localhost:5173; API http://localhost:8000/docs; n8n http://localhost:5678.
## Docs
[Project](docs/PROJECT.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Finance](docs/FINANCE.md) · [Solana](docs/SOLANA.md) · [Team](docs/TEAM.md) · [Plan](docs/PLAN.md) · [Setup](docs/SETUP.md) · [Integrations](docs/INTEGRATIONS.md) · [Agent rules](AGENTS.md) · [Contributing](CONTRIBUTING.md) · [Board](https://github.com/Prittstick22/NetFlow/issues/1).
## Work order
MVP issues #2–5, #8–16 and #20 (William's fixtures first); #5 is the final gate. Features #6–7 and #17–19 only after all MVP tickets close. Submission is mandatory regardless of features.
## Disclosure
NetFlow repository created during the event after pivoting from AgentVault. Pre-event work included concept brainstorming and generic infrastructure in AgentVault. This repository uses similar generic infrastructure; disclose any actual reused code and pre-event work accurately. No settlement or netting application implementation is present in the initial scaffold. Do not claim successful settlement until confirmed.

## Active build
See docs/PLAN.md for the 12:28–14:00 timebox and docs/ARCHITECTURE.md for Mermaid diagrams. Merge main documentation into your branch without discarding active work.
