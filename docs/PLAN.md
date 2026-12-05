# DEMO-ONLY SCOPE FREEZE — 5 December 2026
Build and test ONLY the single hackathon workflow: load the three-company synthetic invoice fixture → compute live deterministic netting → show before/after graph and metrics → review exact recipients and amounts → explicit demo consent → actual Solana devnet settlement with preconfigured authorized wallets → confirmed explorer links. Use the small $25 gross / $3 net test-token case (88% gross volume reduction). Keep basic invalid-input and duplicate/retry protection; show one failure or second case briefly. No hardcoded results or fabricated signatures. No n8n, ElevenLabs, Gemini, FX/multiple currencies, production authentication, report exports or extra features. Do not start new development beyond demo-critical fixes and presentation polish. Stop coding when reliable; freeze by 14:00, record human-narrated demo by 14:30, submit before 15:00. Disclose prototype limitations and omitted integrations in README. This scope overrides earlier feature plans.

---

# Two-hour execution plan — 12:28 start
Hard stop for development 14:00; demo recorded by 14:30; submit by 15:00 (confirm official deadline). Do not use the full remaining time for coding.
- 12:28–12:40: Dev #2 confirm track and small devnet transfer feasibility; Will #20 commit primary fixture and expected results first; Sanaya and Kimia confirm API v1; smoke-test Docker. Post on #1.
- 12:40–13:05: parallel Kimia #8/#9, Sanaya #11/#12, Will #14/#15/#16, Dev #3. Build against same fixture; no waiting for complete components.
- 13:05–13:30: integrate Kimia #10, Sanaya #13, Dev #4; run fixtures, actual authorized devnet settlement and explorer confirmation.
- 13:30–13:45: shared #5 MVP gate, fix critical defects only. ALL MVP #2–5, #8–16, #20 must close before any feature.
- 13:45–14:00: optional tiny features #6,#7,#17–19 only if MVP passes and time safe; otherwise skip. Freeze by 14:00, final smoke, record by 14:30, submit by 15:00.
Primary demo: $25,000 gross -> $3,000 net (88% reduction) using synthetic data, then separately run scaled $25 -> $3 test-token plan for actual devnet execution; clearly distinguish the two. Verify unchanged net balances, consent, confirmed signatures and no fabricated status. No custom program unless required, no production auth, no real funds. If external integration fails, show honest limitation. Check official submission requirements.
