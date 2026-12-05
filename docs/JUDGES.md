# Judges: run the NetFlow demo
**No API keys, no wallet, no sign-ups.** You only need [Git](https://git-scm.com/downloads) and [Docker Desktop](https://www.docker.com/products/docker-desktop/), running. Docker installs everything else.

## 1. Start it (about 3 minutes)
macOS / Linux:
```sh
git clone https://github.com/Prittstick22/NetFlow.git
cd NetFlow
cp .env.example .env
docker compose up --build -d
```
Windows PowerShell: the same, but replace `cp .env.example .env` with `Copy-Item .env.example .env`.

Open **http://localhost:5173** (API docs: http://localhost:8000/docs).

## 2. Try the workflow
1. **Small devnet demo ($25)** → **Calculate net settlement**. Expect gross $25.00, net $3.00, $22.00 settlement volume avoided (88%), and transfers A → B $2.00 and A → C $1.00. Toggle **Before / After** on the network graph.
2. **Headline cycle ($25,000)** shows the same structure at full size: $25,000 → $3,000. It's calculation only; don't settle it with demo wallets.
3. **Invalid input (duplicate ID)** is rejected with a clear message, and no plan is created.
4. On a calculated plan, tick every company's consent box and the review box → **Approve plan**.
5. **Settle on devnet**:
   - *Without wallet setup* (default), you get **"Solana settlement not configured, nothing sent"**. That's the safe refusal. The team's real confirmed transactions are in section 4.
   - *With wallet setup* (section 3), both transfers turn **confirmed** with Solana Explorer links. **Try to pay this plan again** is refused (HTTP 409). If a transfer shows pending/unknown, use **Reconcile**, which checks the chain and never re-sends.

## 3. Optional: live devnet settlement with your own wallets (about 5 minutes)
1. From the `NetFlow` folder (same on every OS):
   ```sh
   docker compose run --rm -v ./secrets:/secrets-rw backend python -m app.integrations.solana.bootstrap --out /secrets-rw
   ```
   It creates local demo keypairs (a fee payer plus companies A–D) in `secrets/` and prints `fee payer <ADDRESS> balance 0.0 SOL`. The automatic airdrop is usually rate-limited, so it stops with *"airdrop failed … Fund <ADDRESS> … and re-run"*. That's expected.
2. Go to https://faucet.solana.com, select **devnet**, paste the **fee-payer** address (not a company address) and request SOL. About 0.02 devnet SOL is enough. Never send real (mainnet) SOL.
3. Run the **same command** again. It creates your own demo SPL token ("NetFlow Demo USD", 6 decimals), funds A–D with 50 tokens each, and prints:
   ```
   SOLANA_TOKEN_MINT=<your mint address>
   SOLANA_TOKEN_DECIMALS=6
   ```
4. Put those two values into `.env`, replacing the empty `SOLANA_TOKEN_MINT=` and `SOLANA_TOKEN_DECIMALS=` lines. Leave every other key blank. Then restart the backend:
   ```sh
   docker compose up -d --force-recreate backend
   ```
5. Repeat section 2 and settle. Each settlement of the $25 demo spends $3 of company A's 50 demo tokens and a tiny amount of devnet SOL.

Keep `secrets/` private. It's gitignored and mounted read-only, and keys never reach the browser. Everyone generates their own wallets; don't reuse the team's.

## 4. Team evidence (already confirmed on devnet)
[A → B $2.00](https://explorer.solana.com/tx/3m9SaMCcC3xtr5Mid2JdCZrFbdd9v2kD2TnK6pQ4T1YxgyNT6TUmLxky3os7iVFZsnZCQxHTzgiBQeZ7Q96HB4VS?cluster=devnet) · [A → C $1.00](https://explorer.solana.com/tx/2EiDtHSXE2Jg7k6EyUmRLzTZV67NQDd8NHCxNJ69azwmL1LWLT5YCFEJhmnduw5s2EhrXCpKnmEiDUTctH8s8SVP?cluster=devnet) (netted $25 → $3 plan). More in the [README](../README.md#devnet-evidence-real-confirmed). Your own run produces different signatures.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `docker: command not found` / cannot connect to the Docker daemon | Start Docker Desktop and wait until it says it's running |
| `env file .env not found` | You skipped `cp .env.example .env` (Windows: `Copy-Item .env.example .env`) |
| Port 5173 or 8000 already in use | Stop the other app, or `docker compose down` an older copy |
| Page loads but buttons error "Cannot reach the backend" | Wait 20 s for the backend health check, then refresh. Check `docker compose ps` |
| Blank page after pulling a newer version | `docker compose exec frontend npm install` then `docker compose restart frontend` |
| Settle says "nothing sent: … balance … < required" | You tried the $25,000 example. Use **Small devnet demo ($25)** |
| Faucet refuses | Try again later. Netting, approval and the team's evidence links still work |

Run the tests: `docker compose exec backend python -m pytest -q`. Stop: `docker compose down` (add `-v` only if you want to wipe the local database).

## Limitations
Synthetic data, single currency (USD cents), team-created devnet token with no monetary value, locally held demo wallets and demo consent (not production custody or identity), sequential (not atomic) multi-transfer settlement. No AI or sponsor integrations (n8n, ElevenLabs, Gemini not implemented).
