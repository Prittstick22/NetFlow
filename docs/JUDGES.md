# Judges: run the NetFlow demo
## 1. Start the project
Install Git and Docker Desktop (Compose v2). Use the working demo branch until merged to main:
```sh
git clone -b feat/integrations https://github.com/Prittstick22/NetFlow.git
cd NetFlow
cp .env.example .env
docker compose up --build -d
```
Windows PowerShell: use Copy-Item .env.example .env instead of cp. Open http://localhost:5173. API docs: http://localhost:8000/docs. No Gemini, Helius, ElevenLabs or n8n key required. Netting and review work without wallets; real settlement requires the next step.
## 2. Create and fund your own devnet wallets
Run this command FIRST, from the repository root:
```sh
docker compose run --rm -v ./secrets:/secrets-rw backend python -m app.integrations.solana.bootstrap --out /secrets-rw
```
It creates local keypairs for fee_payer and companies A–D, prints the fee-payer PUBLIC address, and attempts a devnet airdrop. If the airdrop fails, copy the printed fee-payer public address (not a company wallet, mint address or a team wallet) into https://faucet.solana.com and request devnet SOL; around 0.02 devnet SOL is sufficient for initial setup, subject to network fees and rent. Never send real SOL or mainnet funds. Each judge generates their own address; there is no universal funding wallet. Rerun the same bootstrap command after funding. It reuses local keypairs and creates a fresh six-decimal demo SPL mint and funds each company with 50 test tokens. Keep secrets/ private and never commit it.
## 3. Set the environment
Edit .env with the values printed at the end of YOUR bootstrap:
```dotenv
DATABASE_PATH=/storage/netflow.sqlite3
SOLANA_RPC_URL=https://api.devnet.solana.com
SOLANA_CLUSTER=devnet
SOLANA_TOKEN_MINT=<your printed mint public address>
SOLANA_TOKEN_DECIMALS=6
SOLANA_WALLET_MAP_PATH=/secrets/wallets.json
```
Leave all other API keys blank. Public RPC is used, not Helius; bootstrap itself uses the public devnet endpoint. Do not copy the team's mint or private wallet files. Recreate backend:
```sh
docker compose up -d --force-recreate backend
docker compose exec backend python -m pytest -q
```
## 4. One working workflow
At http://localhost:5173 select Small devnet demo ($25). Generate the plan; view before/after network. Expected gross $25, net $3, avoided volume $22 (88%), A pays B $2 and C $1 in demo tokens. Review the exact transfers, tick all participating company consent boxes and review confirmation, click Approve plan, then Settle on Solana devnet. Wait for actual confirmation and open the explorer links. If pending/unknown, use Reconcile; do not initiate a new payment. The duplicate-payment test should reject a fresh settlement request on a confirmed plan. The $25,000 headline example is for calculation only; do not settle it with the small demo wallets.
## 5. Evidence from the team's demo
Team-reported confirmed devnet transactions: [A→B](https://explorer.solana.com/tx/3m9SaMCcC3xtr5Mid2JdCZrFbdd9v2kD2TnK6pQ4T1YxgyNT6TUmLxky3os7iVFZsnZCQxHTzgiBQeZ7Q96HB4VS?cluster=devnet), [A→C](https://explorer.solana.com/tx/2EiDtHSXE2Jg7k6EyUmRLzTZV67NQDd8NHCxNJ69azwmL1LWLT5YCFEJhmnduw5s2EhrXCpKnmEiDUTctH8s8SVP?cluster=devnet). Your own run generates different signatures.
## 6. Limitations
Synthetic data, single currency, team-created devnet token with no monetary value, locally controlled wallets and demo consent, sequential transfers (not atomic), no production custody/authentication, no AI or sponsor integrations. Faucet/RPC availability may prevent fresh live setup; netting still works and existing explorer evidence remains available. Stop with docker compose down (do not delete volumes or secrets unless intentionally resetting). Never expose keys.
