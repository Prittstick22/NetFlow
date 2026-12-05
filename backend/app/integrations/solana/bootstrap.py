"""One-off devnet setup: demo wallets, labelled demo SPL mint, token accounts and balances.

Run with a WRITABLE secrets mount (the normal /secrets mount is read-only):
  docker compose run --rm -v ./secrets:/secrets-rw backend \
      python -m app.integrations.solana.bootstrap --out /secrets-rw
Idempotent: reuses existing keypairs/mint in the output directory. Devnet only.
Writes keypair files and wallets.json (with /secrets/... paths for the read-only runtime mount).
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from solana.rpc.async_api import AsyncClient
from solana.rpc.models import TxOpts
from solders.keypair import Keypair
from solders.message import Message
from solders.system_program import CreateAccountParams, create_account
from solders.transaction import VersionedTransaction
from spl.token.constants import TOKEN_PROGRAM_ID
from spl.token.instructions import (
    create_idempotent_associated_token_account,
    get_associated_token_address,
    initialize_mint2,
    mint_to_checked,
)
from spl.token.models import InitializeMint2Params, MintToCheckedParams

from app.integrations.solana.adapter import DEVNET_GENESIS_HASH, cents_to_base_units

RPC = "https://api.devnet.solana.com"
DECIMALS = 6
TOKEN_LABEL = "NetFlow Demo USD (devnet test token, no monetary value)"
PARTICIPANTS = {"A": "Company A", "B": "Company B", "C": "Company C", "D": "Company D"}
FUND_CENTS_EACH = 5000  # 50.00 demo USD per participant
MINT_ACCOUNT_SIZE = 82


def keypair(out: Path, name: str) -> Keypair:
    path = out / f"{name}.json"
    if path.exists():
        return Keypair.from_bytes(bytes(json.loads(path.read_text())))
    kp = Keypair()
    path.write_text(json.dumps(list(bytes(kp))))
    print(f"created keypair {name}: {kp.pubkey()}")
    return kp


async def send(client: AsyncClient, ixs, payer: Keypair, signers: list[Keypair]) -> str:
    await asyncio.sleep(3)  # stay under public devnet RPC rate limits
    bh = (await client.get_latest_blockhash()).value
    tx = VersionedTransaction(Message.new_with_blockhash(ixs, payer.pubkey(), bh.blockhash), signers)
    sig = (await client.send_raw_transaction(bytes(tx), TxOpts(skip_confirmation=False))).value
    print(f"  confirmed https://explorer.solana.com/tx/{sig}?cluster=devnet")
    return str(sig)


async def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    async with AsyncClient(RPC, commitment="confirmed") as client:
        if str((await client.get_genesis_hash()).value) != DEVNET_GENESIS_HASH:
            raise SystemExit("not devnet; refusing")
        payer = keypair(out, "fee_payer")
        parts = {pid: keypair(out, pid) for pid in PARTICIPANTS}

        bal = (await client.get_balance(payer.pubkey())).value
        print(f"fee payer {payer.pubkey()} balance {bal / 1e9} SOL")
        if bal < 15_000_000:  # ~0.01 SOL covers mint + 4 token accounts
            try:
                sig = (await client.request_airdrop(payer.pubkey(), 1_000_000_000)).value
                await client.confirm_transaction(sig)
                print("  airdropped 1 SOL")
            except Exception as exc:
                raise SystemExit(
                    f"airdrop failed ({type(exc).__name__}). Fund {payer.pubkey()} with devnet SOL "
                    "at https://faucet.solana.com and re-run."
                )

        mint_kp = keypair(out, "mint")
        if (await client.get_account_info(mint_kp.pubkey())).value is None:
            rent = (await client.get_minimum_balance_for_rent_exemption(MINT_ACCOUNT_SIZE)).value
            print(f"creating mint {mint_kp.pubkey()} ({DECIMALS} decimals)")
            await send(client, [
                create_account(CreateAccountParams(
                    from_pubkey=payer.pubkey(), to_pubkey=mint_kp.pubkey(), lamports=rent,
                    space=MINT_ACCOUNT_SIZE, owner=TOKEN_PROGRAM_ID)),
                initialize_mint2(InitializeMint2Params(
                    decimals=DECIMALS, program_id=TOKEN_PROGRAM_ID, mint=mint_kp.pubkey(),
                    mint_authority=payer.pubkey())),
            ], payer, [payer, mint_kp])
        mint = mint_kp.pubkey()

        for pid, kp in parts.items():
            ata = get_associated_token_address(kp.pubkey(), mint, TOKEN_PROGRAM_ID)
            have = 0
            if (await client.get_account_info(ata)).value is not None:
                have = int((await client.get_token_account_balance(ata)).value.amount)
            target = cents_to_base_units(FUND_CENTS_EACH, DECIMALS)
            if have >= target:
                print(f"{pid} already funded ({have} base units)")
                continue
            print(f"funding {pid} {kp.pubkey()} to {FUND_CENTS_EACH} cents")
            await send(client, [
                create_idempotent_associated_token_account(payer.pubkey(), kp.pubkey(), mint),
                mint_to_checked(MintToCheckedParams(
                    program_id=TOKEN_PROGRAM_ID, mint=mint, dest=ata, mint_authority=payer.pubkey(),
                    amount=target - have, decimals=DECIMALS)),
            ], payer, [payer])

        wallet_map = {
            "cluster": "devnet",
            "mint": str(mint),
            "decimals": DECIMALS,
            "token_label": TOKEN_LABEL,
            "fee_payer": {"pubkey": str(payer.pubkey()), "keypair_path": "/secrets/fee_payer.json"},
            "participants": {
                pid: {"name": PARTICIPANTS[pid], "pubkey": str(kp.pubkey()),
                      "keypair_path": f"/secrets/{pid}.json"}
                for pid, kp in parts.items()
            },
        }
        (out / "wallets.json").write_text(json.dumps(wallet_map, indent=2))
        print(f"\nwrote wallets.json. Set in .env:\nSOLANA_TOKEN_MINT={mint}\nSOLANA_TOKEN_DECIMALS={DECIMALS}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/secrets-rw")
    asyncio.run(main(Path(ap.parse_args().out)))
