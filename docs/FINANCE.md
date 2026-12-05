# Finance contract
All amounts integer USD cents (amount_minor); positive, unique invoice ID, debtor != creditor. Single currency and consenting group. balance[debtor] -= amount; balance[creditor] += amount. Sum balances must be zero. Deterministically pair negative balances with positive balances using min(abs(debt), credit); advance exhausted positions. Verify each participant's net settlement balance equals original balance and all residuals zero. Do not claim minimum number of transfers.
Example: A owes B $10,000; B owes C $8,000; C owes A $7,000. Net A pays B $2,000 and C $1,000. Gross $25,000; net $3,000; reduction 88%; count 3->2. For actual devnet demo scale down if test funds limited; use same scale throughout. Empty gross reduction null. Gross avoided = gross-net, not actual profit. Tests: cycles, chains, disconnected consenting groups, duplicate IDs, zero/negative amounts, deterministic ordering, conservation, large amounts. If disconnected groups lack mutual consent, net separately.

## Current implementation

The pure implementation is `backend/app/finance/calculator.py` and exposes `calculate_netting`. It returns:

- `balances`: the signed net balance for every participant;
- `transfers`: deterministic debtor-to-creditor transfers in participant order; and
- `metrics`: gross and net amounts, avoided volume, reduction percentage, and invoice/transfer counts.

The implementation does not persist plans, request consent, call Solana, or sign transactions. Those responsibilities belong to the API, consent, and integration layers. The fixture contract in `backend/tests/fixtures/demo_invoices.json` covers the three-company cycle, a fully offset cycle, disconnected groups, and the small-value demonstration case. Expected balances and metrics are in `backend/tests/fixtures/demo_expected_results.json`.

Run the focused suite from the backend directory:

```powershell
python -m pytest -q
```

The tests verify conservation for every case, exact integer arithmetic, duplicate and invalid amount rejection, deterministic ordering, and larger participant networks. They do not prove devnet settlement or wallet authorization.
