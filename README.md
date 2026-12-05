# NetFlow
**The fastest payment is the one you no longer need to make.**

Solana — Money That Moves (Superteam UK × Alfrd Hackathon). NetFlow takes the invoices a group of consenting businesses owe each other, calculates the equivalent **net** obligations, asks every participant to approve that exact plan, and then settles the remaining transfers as **real SPL token transfers on Solana devnet**, with signatures anyone can check in Solana Explorer.

> Devnet only. No real money. The settlement token is a demo token we created ("NetFlow Demo USD", no monetary value).

## Judges: quick start (about 3 minutes, no API keys)
**You need:** [Git](https://git-scm.com/downloads) and [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running). Nothing else: no Node, no Python, **no API keys, no wallet, no sign-ups**.

**macOS / Linux**
```sh
git clone https://github.com/Prittstick22/NetFlow.git
cd NetFlow
cp .env.example .env
docker compose up --build -d
```
**Windows (PowerShell)**
```powershell
git clone https://github.com/Prittstick22/NetFlow.git
cd NetFlow
Copy-Item .env.example .env
docker compose up --build -d
```
The first build takes a few minutes. Then open **http://localhost:5173**:
1. Click **Small devnet demo ($25)**, then **Calculate net settlement**. You'll see $25 gross → $3 net (88% less settlement volume), the before/after payment network and each company's net position.
2. Try **Headline cycle ($25,000)** for the full-size numbers, or **Invalid input (duplicate ID)** to see input rejected.
3. Tick every company's consent box and the review box, then **Approve plan**.
4. **Settle on devnet** needs funded devnet wallets on *your* machine (optional, below). Without them it safely refuses with "nothing sent". To see real settlements, use the team's confirmed transactions under [Devnet evidence](#devnet-evidence-real-confirmed).

Optional: `docker compose exec backend python -m pytest -q` runs the backend test suite. API docs are at http://localhost:8000/docs. Stop with `docker compose down`.

### What keys and accounts are needed?
| Item | Needed? | Notes |
|---|---|---|
| Gemini / OpenAI / any LLM key | **No** | No AI in the app |
| ElevenLabs, n8n | **No** | Not implemented |
| Solana RPC key (Helius etc.) | **No** | Uses the free public devnet RPC |
| Wallet (Phantom etc.) | **No** | Demo wallets are generated locally |
| Devnet SOL | Only for live settlement | About 0.02 free devnet SOL from https://faucet.solana.com |

### Optional: live settlement on your own devnet wallets (about 5 more minutes)
1. **Create local demo wallets.** Run this from the `NetFlow` folder (same command on Windows and macOS/Linux):
   ```sh
   docker compose run --rm -v ./secrets:/secrets-rw backend python -m app.integrations.solana.bootstrap --out /secrets-rw
   ```
   It prints `fee payer <ADDRESS> balance 0.0 SOL`. The public devnet faucet usually rate-limits automatic airdrops, so it then stops with *"airdrop failed … Fund <ADDRESS> … and re-run"*. That is expected.
2. **Get free devnet SOL.** Open https://faucet.solana.com, choose **devnet**, paste that fee-payer address and request SOL. Never send real (mainnet) SOL.
3. **Run the same command again.** It creates the demo token, funds companies A–D with 50 demo USD each, and ends by printing two lines:
   ```
   SOLANA_TOKEN_MINT=<your mint address>
   SOLANA_TOKEN_DECIMALS=6
   ```
4. **Paste those two lines into `.env`,** replacing the empty `SOLANA_TOKEN_MINT=` and `SOLANA_TOKEN_DECIMALS=` lines. Then run `docker compose up -d --force-recreate backend`.
5. Back at http://localhost:5173: Small devnet demo ($25) → Calculate → consent → Approve plan → **Settle on devnet**. Both transfers turn **confirmed** with Solana Explorer links. **Try to pay this plan again** is refused (409).

Wallet keys stay in your local `secrets/` folder (gitignored, mounted read-only). They are never sent to the browser or anywhere else. More detail and troubleshooting: [docs/JUDGES.md](docs/JUDGES.md).

## The problem
A treasury manager in a group of businesses with recurring reciprocal invoices pays every invoice gross, even though much of it cancels out. Example (synthetic): A owes B $10,000, B owes C $8,000, C owes A $7,000. Gross: **$25,000 in 3 payments**. Net: A pays B $2,000 and C $1,000, **$3,000 in 2 payments**, with an **88% reduction in settlement volume**. Every company ends with exactly the same net position.

Multilateral netting is established finance, not a new invention. Here it is automated before payment and settled on-chain with verifiable receipts. "Volume avoided" is settlement volume, **not** profit or fees saved.

## How it works
```
Invoices (JSON/CSV, integer USD cents)
  → validation (#11) → deterministic netting engine (#14–16): balances, net transfers, conservation check
  → immutable plan in SQLite (#12), content-hashed
  → explicit consent from every involved participant, bound to that plan hash (#13)
  → settle with Idempotency-Key: independent re-verification → Solana adapter (#3/#4):
       devnet genesis check → mint/decimals checked on chain → keypair ↔ wallet check → balances
       → simulate → signature saved BEFORE broadcast → send once → confirm
  → confirmed / partial / failed / settling (unknown → reconcile by chain lookup, never re-sent)
```
- Money is integer cents end to end. Cents are converted to token base units exactly (`cents × 10^(decimals−2)`).
- No AI is involved in any calculation, consent or signing.
- Duplicate-payment protection: an atomic `approved → settling` state change, a stored Idempotency-Key, write-once signatures, and no automatic retry of an unknown broadcast.
- Architecture diagrams: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). API: [docs/API.md](docs/API.md).

## Devnet evidence (real, confirmed)
| What | Link |
|---|---|
| Demo mint `AGg6Bdg3XFtoHwSmQEpjeFw2979bhLQypWDzvMwBYhE4` (6 decimals) created | [tx](https://explorer.solana.com/tx/2PAmP5wHZAKyo4hojVDmEZQt9562G7UxXShtVxKiLi9Xk7z8hfDKGKzarK35xj9DtuPmKiyq6GCiEd9M98jLTJdw?cluster=devnet) |
| Smoke test A → B 1¢ | [tx](https://explorer.solana.com/tx/3AzTrHQMEu2VHpWMZUub4ufgZymKhrvgFv95w2p6SuapFBmfj5msHuaBtTMkdNS8rSdkoKgfkYcuAHVBjq3WtTFq?cluster=devnet) |
| Netted plan via API ($25 gross → $3 net, 88%): A → B 200¢ | [tx](https://explorer.solana.com/tx/3m9SaMCcC3xtr5Mid2JdCZrFbdd9v2kD2TnK6pQ4T1YxgyNT6TUmLxky3os7iVFZsnZCQxHTzgiBQeZ7Q96HB4VS?cluster=devnet) |
| Same plan: A → C 100¢ | [tx](https://explorer.solana.com/tx/2EiDtHSXE2Jg7k6EyUmRLzTZV67NQDd8NHCxNJ69azwmL1LWLT5YCFEJhmnduw5s2EhrXCpKnmEiDUTctH8s8SVP?cluster=devnet) |

Both plan transfers were checked as `finalized` with no error via raw RPC, and the token balances moved by exactly the planned amounts. Repeating the settle request with the same Idempotency-Key returned the stored result without paying again. A new key was rejected with HTTP 409.

The on-chain demo uses a 1:1000 scaled copy of the headline example ($25 → $3) because the test token supply is small. The $25,000 example is computed by the same engine and is shown as numbers only.

## What was built today, reused, mocked
**Built during the event (in this repository):** the finance engine, invoice validation, SQLite plan, consent and transfer journal, the plan/approve/settle/reconcile API, the Solana devnet adapter and bootstrap, the frontend, tests and docs.

**Reused:** generic Docker/FastAPI/Vite project scaffolding similar to the team's pre-event AgentVault infrastructure. Pre-event work was concept brainstorming plus that generic infrastructure. No code from any earlier finance project was reused. Open-source libraries:

| Library | Licence |
|---|---|
| FastAPI 0.115, Pydantic 2, pytest 8 | MIT |
| Uvicorn 0.34, HTTPX 0.28 | BSD-3-Clause |
| solana-py 0.42 | MIT |
| solders 0.29 | see project repository (licence not declared in package metadata) |
| React 19, Vite 6, @vitejs/plugin-react, @xyflow/react 13 (React Flow) | MIT |

AI coding assistants were used during development. The demo narration is human.

**Mocked / simplified:**
- Settlement uses a team-created demo SPL token on devnet, not a real stablecoin.
- Participants are 4 demo companies whose devnet keypairs are held by the local server. Consent is an explicit demo approval step, not production identity verification or custody.
- Multi-transfer settlement is sequential, not atomic. A mid-plan failure is reported as `partial`.
- The unknown/expired-broadcast reconciliation path is covered by automated tests but was not induced live on devnet.

**Not implemented:** n8n reconciliation workflow (#6), ElevenLabs voice assistant (#7), multi-currency (#24), production authentication, mainnet.

## Team
Dev (@Prittstick22): Solana integration, integration lead · Sanaya (@Sanaya-De-Silva): API and storage · William (@WilliamParis1): finance engine and fixtures · Kimia (@KimiaJamshidi): frontend.

## Docs
Scope: a demo-only freeze with one workflow (netting → consent → devnet settlement); see [docs/SCOPE_FREEZE.md](docs/SCOPE_FREEZE.md).
[Judges guide](docs/JUDGES.md) · [Project](docs/PROJECT.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Finance](docs/FINANCE.md) · [Solana](docs/SOLANA.md) · [Judging](docs/JUDGING.md) · [Demo script](docs/DEMO.md) · [Team](docs/TEAM.md) · [Plan](docs/PLAN.md) · [Setup](docs/SETUP.md) · [Integrations](docs/INTEGRATIONS.md) · [Agent rules](AGENTS.md) · [Contributing](CONTRIBUTING.md) · [Board](https://github.com/Prittstick22/NetFlow/issues/1)
