"""Offline tests for the Solana adapter safety logic (no network, no real keys)."""
import asyncio
import json

import pytest
from solders.hash import Hash
from solders.keypair import Keypair

from app.integrations.solana.adapter import (
    SettlementError,
    SolanaAdapter,
    SolanaConfig,
    Wallet,
    cents_to_base_units,
    load_keypair,
)


def test_cents_to_base_units_exact():
    assert cents_to_base_units(200, 6) == 2_000_000
    assert cents_to_base_units(1, 2) == 1
    assert cents_to_base_units(10**12, 9) == 10**19  # large values stay exact (no floats)


@pytest.mark.parametrize("amount,decimals", [(0, 6), (-1, 6), (1.5, 6), (True, 6), (100, 1), ("100", 6)])
def test_cents_to_base_units_rejects(amount, decimals):
    with pytest.raises(SettlementError):
        cents_to_base_units(amount, decimals)


@pytest.fixture
def setup(tmp_path):
    keys = {name: Keypair() for name in ["fee_payer", "A", "B"]}
    for name, kp in keys.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(list(bytes(kp))))
    w = lambda pid: Wallet(pid, keys[pid].pubkey(), str(tmp_path / f"{pid}.json"))
    cfg = SolanaConfig(
        rpc_url="http://unused", cluster="devnet", mint=Keypair().pubkey(), decimals=6,
        token_label="test", fee_payer=w("fee_payer"), participants={"A": w("A"), "B": w("B")},
    )
    return cfg, keys, tmp_path


def test_keypair_must_match_mapped_wallet(setup):
    cfg, keys, tmp = setup
    assert load_keypair(cfg.participants["A"]).pubkey() == keys["A"].pubkey()
    forged = Wallet("A", Keypair().pubkey(), str(tmp / "A.json"))
    with pytest.raises(SettlementError):
        load_keypair(forged)
    with pytest.raises(SettlementError):
        load_keypair(Wallet("X", Keypair().pubkey(), None))


def test_build_transaction_signers_and_signature(setup):
    cfg, keys, _ = setup
    adapter = SolanaAdapter(cfg, client=object())
    tx = adapter.build_transaction(
        {"id": "t1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 200}, Hash.default()
    )
    signers = list(tx.message.account_keys[: tx.message.header.num_required_signatures])
    assert signers == [keys["fee_payer"].pubkey(), keys["A"].pubkey()]
    assert tx.verify_with_results() == [True, True]


@pytest.mark.parametrize("transfer", [
    {"id": "t", "debtor_id": "A", "creditor_id": "A", "amount_minor": 1},
    {"id": "t", "debtor_id": "A", "creditor_id": "Z", "amount_minor": 1},
    {"id": "t", "debtor_id": "A", "creditor_id": "B", "amount_minor": 0},
    {"id": "t", "debtor_id": "A", "creditor_id": "B", "amount_minor": 1.0},
    {"id": "t", "debtor_id": "A", "creditor_id": "B"},
])
def test_build_transaction_rejects_invalid(setup, transfer):
    adapter = SolanaAdapter(setup[0], client=object())
    with pytest.raises(SettlementError):
        adapter.build_transaction(transfer, Hash.default())


class FakeClient:
    """Fake RPC: devnet genesis, simulation ok, broadcast raises (ambiguous outcome)."""
    def __init__(self, sim_err=None, send_raises=True):
        self.sim_err, self.send_raises, self.sent = sim_err, send_raises, 0

    async def get_latest_blockhash(self):
        V = type("V", (), {"blockhash": Hash.default(), "last_valid_block_height": 100})
        return type("R", (), {"value": V})

    async def simulate_transaction(self, tx):
        return type("R", (), {"value": type("S", (), {"err": self.sim_err})})

    async def send_raw_transaction(self, raw, opts=None):
        self.sent += 1
        if self.send_raises:
            raise ConnectionError("timeout")


def test_signature_journaled_before_broadcast_and_unknown_not_retried(setup):
    cfg = setup[0]
    client = FakeClient()
    journal = []
    adapter = SolanaAdapter(cfg, client=client)
    t = {"id": "t1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 200}
    result = asyncio.run(adapter.execute_transfer(t, lambda *a: journal.append(a)))
    assert result["status"] == "unknown"
    assert journal == [("t1", result["signature"], 100)]
    assert client.sent == 1  # exactly one broadcast, no automatic retry
    assert result["explorer_url"] is None


def test_journal_failure_prevents_broadcast(setup):
    client = FakeClient()
    adapter = SolanaAdapter(setup[0], client=client)

    def bad_journal(*a):
        raise RuntimeError("db down")

    with pytest.raises(RuntimeError):
        asyncio.run(adapter.execute_transfer(
            {"id": "t1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 200}, bad_journal))
    assert client.sent == 0


def test_simulation_failure_not_broadcast(setup):
    client = FakeClient(sim_err="InsufficientFunds")
    adapter = SolanaAdapter(setup[0], client=client)
    journal = []
    result = asyncio.run(adapter.execute_transfer(
        {"id": "t1", "debtor_id": "A", "creditor_id": "B", "amount_minor": 200}, lambda *a: journal.append(a)))
    assert result["status"] == "failed" and result["signature"] is None
    assert client.sent == 0 and journal == []
