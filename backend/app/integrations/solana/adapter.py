"""Solana devnet SPL token settlement adapter (owner: Dev, issues #3/#4).

Safety rules enforced here:
- devnet only: the RPC's genesis hash must equal the devnet genesis hash;
- the configured mint and decimals are checked against the chain;
- only wallets in the server-side wallet map are used, and each keypair file
  must match its mapped public key;
- cents are converted to base units with integer arithmetic only;
- each transaction is simulated, then its signature is journaled BEFORE broadcast;
- unknown outcomes are never re-sent; `reconcile` only inspects the chain.
No AI is involved in any amount calculation or signing.
"""
from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Union

from solana.rpc.async_api import AsyncClient
from solana.rpc.models import TxOpts
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction
from spl.token.constants import TOKEN_PROGRAM_ID
from spl.token.instructions import (
    create_idempotent_associated_token_account,
    get_associated_token_address,
    transfer_checked,
)
from spl.token.models import TransferCheckedParams

DEVNET_GENESIS_HASH = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
EXPLORER_TX_URL = "https://explorer.solana.com/tx/{signature}?cluster=devnet"
MIN_FEE_PAYER_LAMPORTS = 2_000_000  # 0.002 SOL, ~400 transfer fees
CONFIRM_TIMEOUT_SECONDS = 45.0
CONFIRM_POLL_SECONDS = 1.0

Journal = Callable[[str, str, int], Union[None, Awaitable[None]]]


class SettlementError(Exception):
    """A pre-flight or configuration check failed; nothing was broadcast."""


def explorer_url(signature: str) -> str:
    return EXPLORER_TX_URL.format(signature=signature)


def cents_to_base_units(amount_minor: int, decimals: int) -> int:
    """Exact integer conversion of USD cents to token base units."""
    if type(amount_minor) is not int or type(decimals) is not int:
        raise SettlementError("amount_minor and decimals must be integers")
    if amount_minor <= 0:
        raise SettlementError("amount_minor must be positive")
    if decimals < 2:
        raise SettlementError("token decimals must be >= 2 to represent cents exactly")
    return amount_minor * 10 ** (decimals - 2)


@dataclass(frozen=True)
class Wallet:
    participant_id: str
    pubkey: Pubkey
    keypair_path: str | None


@dataclass(frozen=True)
class SolanaConfig:
    rpc_url: str
    cluster: str
    mint: Pubkey
    decimals: int
    token_label: str
    fee_payer: Wallet
    participants: dict[str, Wallet]

    @classmethod
    def from_env(cls) -> "SolanaConfig":
        cluster = os.environ.get("SOLANA_CLUSTER", "")
        if cluster != "devnet":
            raise SettlementError("SOLANA_CLUSTER must be 'devnet'")
        map_path = os.environ.get("SOLANA_WALLET_MAP_PATH", "/secrets/wallets.json")
        try:
            data = json.loads(Path(map_path).read_text())
        except (OSError, ValueError) as exc:
            raise SettlementError(f"wallet map unreadable at {map_path}") from exc
        mint_env = os.environ.get("SOLANA_TOKEN_MINT", "")
        decimals_env = os.environ.get("SOLANA_TOKEN_DECIMALS", "")
        if not mint_env or not decimals_env.isdigit():
            raise SettlementError("SOLANA_TOKEN_MINT and SOLANA_TOKEN_DECIMALS must be set")
        if data.get("cluster") != "devnet":
            raise SettlementError("wallet map is not marked devnet")
        if data.get("mint") != mint_env or data.get("decimals") != int(decimals_env):
            raise SettlementError("wallet map mint/decimals do not match .env")

        def wallet(pid: str, entry: dict) -> Wallet:
            return Wallet(pid, Pubkey.from_string(entry["pubkey"]), entry.get("keypair_path"))

        return cls(
            rpc_url=os.environ.get("SOLANA_RPC_URL", "https://api.devnet.solana.com"),
            cluster=cluster,
            mint=Pubkey.from_string(mint_env),
            decimals=int(decimals_env),
            token_label=data.get("token_label", "devnet demo token"),
            fee_payer=wallet("fee_payer", data["fee_payer"]),
            participants={pid: wallet(pid, e) for pid, e in data["participants"].items()},
        )

    def public_wallets(self) -> dict:
        """Safe-to-expose public info (no key paths)."""
        return {
            "cluster": self.cluster,
            "mint": str(self.mint),
            "decimals": self.decimals,
            "token_label": self.token_label,
            "participants": {pid: str(w.pubkey) for pid, w in self.participants.items()},
        }


def load_keypair(wallet: Wallet) -> Keypair:
    """Load a server-side demo keypair and prove it controls the mapped public key."""
    if not wallet.keypair_path:
        raise SettlementError(f"no authorized signing key for {wallet.participant_id}")
    try:
        raw = json.loads(Path(wallet.keypair_path).read_text())
        kp = Keypair.from_bytes(bytes(raw))
    except (OSError, ValueError) as exc:
        raise SettlementError(f"keypair for {wallet.participant_id} unreadable") from exc
    if kp.pubkey() != wallet.pubkey:
        raise SettlementError(f"keypair does not match mapped wallet for {wallet.participant_id}")
    return kp


def _transfer_fields(transfer: dict) -> tuple[str, str, str, int]:
    try:
        tid, debtor, creditor, amount = (
            transfer["id"], transfer["debtor_id"], transfer["creditor_id"], transfer["amount_minor"],
        )
    except KeyError as exc:
        raise SettlementError(f"transfer missing field {exc}") from exc
    if debtor == creditor:
        raise SettlementError("debtor and creditor must differ")
    if type(amount) is not int or amount <= 0:
        raise SettlementError("amount_minor must be a positive integer")
    return str(tid), str(debtor), str(creditor), amount


class SolanaAdapter:
    def __init__(self, config: SolanaConfig | None = None, client: AsyncClient | None = None):
        self.config = config or SolanaConfig.from_env()
        self.client = client or AsyncClient(self.config.rpc_url, commitment="confirmed")

    async def close(self) -> None:
        await self.client.close()

    async def __aenter__(self) -> "SolanaAdapter":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    def _wallet(self, pid: str) -> Wallet:
        if pid not in self.config.participants:
            raise SettlementError(f"participant {pid} has no authorized devnet wallet")
        return self.config.participants[pid]

    def ata(self, owner: Pubkey) -> Pubkey:
        return get_associated_token_address(owner, self.config.mint, TOKEN_PROGRAM_ID)

    async def verify_cluster(self) -> None:
        genesis = str((await self.client.get_genesis_hash()).value)
        if genesis != DEVNET_GENESIS_HASH:
            raise SettlementError("RPC is not Solana devnet (genesis hash mismatch); refusing")

    async def verify_mint(self) -> None:
        info = (await self.client.get_account_info(self.config.mint)).value
        if info is None:
            raise SettlementError("configured mint does not exist on devnet")
        if info.owner != TOKEN_PROGRAM_ID:
            raise SettlementError("configured mint is not an SPL Token mint")
        data = bytes(info.data)
        if len(data) < 46 or data[45] != 1:
            raise SettlementError("configured mint is not initialized")
        if data[44] != self.config.decimals:
            raise SettlementError(
                f"mint decimals on chain ({data[44]}) differ from configured ({self.config.decimals})"
            )

    async def token_balance(self, owner: Pubkey) -> int:
        resp = await self.client.get_token_account_balance(self.ata(owner))
        return int(resp.value.amount)

    async def preflight(self, transfers: list[dict]) -> None:
        """Verify everything before any signing. Raises SettlementError; broadcasts nothing."""
        await self.verify_cluster()
        await self.verify_mint()
        load_keypair(self.config.fee_payer)
        lamports = (await self.client.get_balance(self.config.fee_payer.pubkey)).value
        if lamports < MIN_FEE_PAYER_LAMPORTS:
            raise SettlementError("fee payer has insufficient devnet SOL")
        needed: dict[str, int] = {}
        for t in transfers:
            _, debtor, creditor, amount = _transfer_fields(t)
            load_keypair(self._wallet(debtor))
            self._wallet(creditor)
            needed[debtor] = needed.get(debtor, 0) + cents_to_base_units(amount, self.config.decimals)
        for debtor, units in sorted(needed.items()):
            try:
                have = await self.token_balance(self._wallet(debtor).pubkey)
            except Exception as exc:  # missing token account
                raise SettlementError(f"{debtor} has no token account for the mint") from exc
            if have < units:
                raise SettlementError(f"{debtor} token balance {have} < required {units} base units")

    def build_transaction(self, transfer: dict, blockhash) -> VersionedTransaction:
        _, debtor, creditor, amount = _transfer_fields(transfer)
        fee_payer = load_keypair(self.config.fee_payer)
        debtor_kp = load_keypair(self._wallet(debtor))
        creditor_pk = self._wallet(creditor).pubkey
        ixs = [
            create_idempotent_associated_token_account(
                payer=fee_payer.pubkey(), owner=creditor_pk, mint=self.config.mint
            ),
            transfer_checked(
                TransferCheckedParams(
                    program_id=TOKEN_PROGRAM_ID,
                    source=self.ata(debtor_kp.pubkey()),
                    mint=self.config.mint,
                    dest=self.ata(creditor_pk),
                    owner=debtor_kp.pubkey(),
                    amount=cents_to_base_units(amount, self.config.decimals),
                    decimals=self.config.decimals,
                )
            ),
        ]
        msg = Message.new_with_blockhash(ixs, fee_payer.pubkey(), blockhash)
        return VersionedTransaction(msg, [fee_payer, debtor_kp])

    async def execute_transfer(self, transfer: dict, journal: Journal) -> dict:
        """Sign, journal, broadcast once, confirm. Never retries a broadcast.

        `journal(transfer_id, signature, last_valid_block_height)` is called after signing and
        BEFORE broadcast; if it raises, nothing is sent.
        """
        tid = _transfer_fields(transfer)[0]
        result = {"id": tid, "status": "failed", "signature": None, "explorer_url": None, "error": None}
        bh = (await self.client.get_latest_blockhash()).value
        tx = self.build_transaction(transfer, bh.blockhash)

        sim = (await self.client.simulate_transaction(tx)).value
        if sim.err is not None:
            result["error"] = f"simulation failed, not broadcast: {sim.err}"
            return result

        signature = str(tx.signatures[0])
        maybe = journal(tid, signature, bh.last_valid_block_height)
        if asyncio.iscoroutine(maybe):
            await maybe
        result["signature"] = signature
        result["last_valid_block_height"] = bh.last_valid_block_height

        try:
            await self.client.send_raw_transaction(
                bytes(tx), TxOpts(skip_confirmation=True, skip_preflight=True, max_retries=5)
            )
        except Exception as exc:  # ambiguous: may or may not have reached the cluster
            result["status"] = "unknown"
            result["error"] = f"broadcast outcome unknown, reconcile before any retry: {type(exc).__name__}"
            return result

        result["status"] = await self._await_confirmation(signature)
        if result["status"] == "confirmed":
            result["explorer_url"] = explorer_url(signature)
        elif result["status"] == "unknown":
            result["error"] = "not confirmed within timeout; reconcile before any retry"
        else:
            result["error"] = "transaction failed on chain"
        return result

    async def _status(self, signature: str) -> str | None:
        resp = await self.client.get_signature_statuses(
            [Signature.from_string(signature)], search_transaction_history=True
        )
        st = resp.value[0]
        if st is None:
            return None
        if st.err is not None:
            return "failed"
        if st.confirmation_status is not None and str(st.confirmation_status).split(".")[-1].lower() in (
            "confirmed", "finalized",
        ):
            return "confirmed"
        return None

    async def _await_confirmation(self, signature: str) -> str:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + CONFIRM_TIMEOUT_SECONDS
        while loop.time() < deadline:
            status = await self._status(signature)
            if status:
                return status
            await asyncio.sleep(CONFIRM_POLL_SECONDS)
        return "unknown"

    async def reconcile(self, signature: str, last_valid_block_height: int | None = None) -> str:
        """Chain lookup only, never re-sends.

        Returns confirmed/failed from the chain. If the signature is not found and its
        blockhash has expired, it can never land: returns "expired" (safe to treat as not sent,
        a new transfer then needs fresh explicit approval). Otherwise "unknown".
        """
        status = await self._status(signature)
        if status:
            return status
        if last_valid_block_height is not None:
            height = (await self.client.get_block_height()).value
            if height > last_valid_block_height:
                return "expired"
        return "unknown"
