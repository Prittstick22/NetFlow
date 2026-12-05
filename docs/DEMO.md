# Demo and pitch scripts (#22)
Human narration only (no AI voice). Record after the 14:00 freeze and by 14:30; submit on BuilderBase before 15:00 London. Run everything live on Dev's machine (it holds the devnet keys).

## Before recording (2 min)
- `docker compose up -d`, open http://localhost:5173, hard-refresh.
- Each settlement costs about 0.00001 devnet SOL and 3 demo USD from Company A, so there's plenty left. Have one Solana Explorer tab open.
- Do a full dry run once so nothing is a surprise.

## 2-minute demo video
| Time | On screen | Say (roughly) |
|---|---|---|
| 0:00–0:15 | Title / header | "Treasury teams in a group of businesses that invoice each other pay every invoice gross, even though most of it cancels out. That ties up liquidity and creates payments that never needed to happen." |
| 0:15–0:40 | Load **Headline cycle ($25,000)**, **Calculate net settlement**. Toggle Before → After | "A owes B $10k, B owes C $8k, C owes A $7k: $25,000 in three payments. NetFlow's deterministic engine nets it to $3,000 in two payments, an 88% reduction in settlement volume, and every company's net position is preserved exactly." (Say "settlement volume", not "savings".) |
| 0:40–1:15 | Load **Small devnet demo ($25)**, **Calculate net settlement**, tick consents + review, Approve, **Settle on devnet**, click a signature → Explorer | "Same structure at demo scale. Every company approves this exact plan, bound to a hash. Edits create a new plan. Settle sends real SPL token transfers on Solana devnet. Here's the confirmed transaction in Solana Explorer." |
| 1:15–1:35 | Click **Try to pay this plan again** (409 shown), then load **Invalid input** → Calculate (rejected) | "Paying twice is impossible: a second attempt is refused. Signatures are saved before broadcast, and an unknown outcome is checked on chain, never re-sent. Bad input is rejected before anything is created." |
| 1:35–1:50 | README / architecture | "Integer cents end to end, independent conservation checks before signing, and no AI anywhere in the money path. Solana does the settlement itself, with a public receipt for every net transfer." |
| 1:50–2:00 | Closing | "First customers: B2B payment platforms and supplier networks with recurring reciprocal invoices. Before real money, the next constraint is legal netting agreements, custody, and settlement-failure handling." |

Do **not** show or mention n8n or ElevenLabs (not implemented). Only say "confirmed" when the UI shows it.

## 3-minute pitch video (Problem · Solution · Demo · Team · Roadmap)
1. **Problem (30s).** Cross-company invoice settlement is slow and expensive, and it's gross: businesses that owe each other still send every payment in full.
2. **Solution (40s).** NetFlow runs multilateral netting before payment, gets explicit consent to the exact plan, then settles only the net difference on Solana. Netting is established finance. What's new is automating it end to end with verifiable on-chain receipts and stablecoin-speed settlement.
3. **Demo (60s).** A shortened version of the demo video: the 88% headline, then the confirmed devnet transfer in Explorer.
4. **Team (20s).** Dev: Solana integration and lead. Sanaya: API and storage. William: finance engine. Kimia: frontend. Built in one day.
5. **Roadmap (30s).** Real stablecoin (USDC) on devnet, then a pilot. Customer-held wallets with multisig consent instead of server-held demo keys. Atomic multi-transfer settlement via a program. Netting-agreement onboarding. Reconciliation notifications (n8n) and multi-currency. First pilot constraint: legal and operational consent and custody before real money.

## Submission checklist
- [ ] PR #25 merged into develop, then main (judges see `main`'s README)
- [ ] Repo public ✅ (verified 13:30)
- [ ] Demo video (2 min, Loom or unlisted YouTube) + pitch video (3 min)
- [ ] BuilderBase entry by one person, all four members listed, before 15:00
- [ ] Submission receipt saved; post on #1 / #22
