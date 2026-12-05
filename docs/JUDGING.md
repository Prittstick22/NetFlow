# Solana judging and submission checklist
Source: rules and judging text shared by team lead on 5 December 2026. Confirm official track brief with organiser. Build core workflow during hackathon; credit reused starters/libraries and licences. No reuse of earlier finance project code or reskin. Use synthetic data/devnet funds, never live customer data or credentials. Human narrates video; AI narration prohibited. Label all mock features; never present mocked integrations as working. README must say what built today, what reused, what mocked. Ask organiser about any uncertain reuse.
## Five criteria and evidence
1. Real-world importance: treasury manager in a consenting B2B netting group needs to settle a batch and reduce gross liquidity required.
2. Prototype: real input -> validated invoices -> net plan -> explicit review and consent -> devnet transfer -> confirmed signature and explorer link. Show pending/failed status and safe retry/reconciliation.
3. Originality: automate multilateral netting before payment, with before/after network and verifiable net balances. Netting is established; do not claim invented technique.
4. Technical depth: deterministic integer-cents accounting; independently verify conservation; Solana executes token payments; check an existing signature before retry; no fake signatures. Do not equate gross volume avoided with cost savings.
5. Commercial: first customer B2B payment/treasury platform or consenting supplier network; needs agreed obligations, consent and authorized wallets. First pilot constraint: legal/operational consent, custody and settlement failure handling before real money.
## Two-minute human-narrated demo (record by 14:30, submit before 15:00 London)
0:00–0:15 identify treasury manager and payment problem.
0:15–0:40 import shared synthetic invoice case, show gross/net balances and 88% volume reduction (only if computed live).
0:40–1:15 review exact amount/recipients, approve, execute small-value devnet plan; show real confirmed signature and explorer. If pending, show status; never fabricate confirmation.
1:15–1:35 second case or duplicate/invalid input; show useful failure behavior and existing signature check.
1:35–1:50 optional working n8n execution history or ElevenLabs voice interaction (only if truly working); otherwise explain engineering decision and first customer.
1:50–2:00 conclusion and commercial next constraint. Public GitHub README with built/reused/mocked disclosures, confirmed signature, cluster and token details. One person submits in BuilderBase before 15:00. Finalists live 3 minutes + 1 minute Q&A.
## Sponsor features
MVP first. n8n: manual trigger or confirmed-settlement event -> validate one record -> useful notification/reconciliation action; show execution history and failure location. Test accounts only. ElevenLabs: live read-only voice explanation of verified plan, not AI-narrated demo. Gemini optional natural-language explanation only, never authoritative finance or signing. Keys in local .env only; generic LLM_API_KEY can hold Gemini key if provider=gemini and code explicitly supports it. Never send wallet private keys, credentials or raw sensitive data to model or external workflow. If not implemented, disclose as not implemented.
