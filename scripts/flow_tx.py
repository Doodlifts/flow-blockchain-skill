#!/usr/bin/env python3
"""
Flow Blockchain Transaction Utility

Send Cadence transactions to Flow networks. Handles signing, submission, and
status tracking. Requires Flow CLI with a configured account.

Usage:
    python3 flow_tx.py --network testnet --signer testnet-account --file transfer.cdc --args '[{"type":"UFix64","value":"10.0"},{"type":"Address","value":"0x01"}]'
    python3 flow_tx.py --network testnet --signer testnet-account --cadence "transaction { prepare(s: &Account) { log(s.address) } }"
    python3 flow_tx.py --status <tx_id> --network testnet

Requires:
    - Flow CLI installed and a flow.json with account configuration
    - Account key available (file-based or KMS)
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time


def run_flow_cli(args: list[str], timeout: int = 60) -> dict:
    """Execute a flow CLI command."""
    cmd = ["flow"] + args
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "returncode": result.returncode,
            "success": result.returncode == 0,
        }
    except FileNotFoundError:
        return {"error": "Flow CLI not installed.", "success": False}
    except subprocess.TimeoutExpired:
        return {"error": f"Timed out after {timeout}s", "success": False}


def send_transaction(
    network: str,
    signer: str,
    cadence: str = None,
    file: str = None,
    args_json: str = None,
    gas_limit: int = 1000,
) -> dict:
    """Send a Cadence transaction."""
    cmd = ["transactions", "send", "--network", network, "--signer", signer,
           "--gas-limit", str(gas_limit), "-o", "json"]

    if args_json:
        cmd.extend(["--args-json", args_json])

    tmpfile_path = None
    if file:
        cmd.append(file)
    elif cadence:
        import os
        tmpfile = tempfile.NamedTemporaryFile(mode="w", suffix=".cdc", delete=False)
        tmpfile.write(cadence)
        tmpfile.flush()
        tmpfile.close()
        tmpfile_path = tmpfile.name
        cmd.append(tmpfile_path)
    else:
        return {"error": "Provide --cadence or --file", "success": False}

    try:
        result = run_flow_cli(cmd, timeout=120)

        if result["success"]:
            try:
                parsed = json.loads(result["stdout"])
                return {"success": True, "transaction": parsed}
            except json.JSONDecodeError:
                return {"success": True, "raw": result["stdout"]}
        return result
    finally:
        if tmpfile_path:
            os.unlink(tmpfile_path)


def get_tx_status(network: str, tx_id: str) -> dict:
    """Check transaction status."""
    result = run_flow_cli([
        "transactions", "status", tx_id, "--network", network, "-o", "json"
    ])
    if result["success"]:
        try:
            return {"success": True, "status": json.loads(result["stdout"])}
        except json.JSONDecodeError:
            return {"success": True, "raw": result["stdout"]}
    return result


def wait_for_seal(network: str, tx_id: str, timeout: int = 60) -> dict:
    """Wait for transaction to be sealed."""
    start = time.time()
    while time.time() - start < timeout:
        result = get_tx_status(network, tx_id)
        if not result["success"]:
            return result
        status = result.get("status", {})
        if isinstance(status, dict) and status.get("status") == "SEALED":
            return {"success": True, "sealed": True, "status": status}
        time.sleep(2)
    return {"success": False, "error": f"Transaction not sealed after {timeout}s"}


# --- Common Transaction Templates ---

TEMPLATES = {
    "transfer_flow": """
import FungibleToken from {fungible_token}
import FlowToken from {flow_token}

transaction(amount: UFix64, to: Address) {{
    let sentVault: @{{FungibleToken.Vault}}

    prepare(signer: auth(BorrowValue) &Account) {{
        let vaultRef = signer.storage.borrow<auth(FungibleToken.Withdraw) &FlowToken.Vault>(
            from: /storage/flowTokenVault
        ) ?? panic("Could not borrow Flow token vault")
        self.sentVault <- vaultRef.withdraw(amount: amount)
    }}

    execute {{
        let receiverRef = getAccount(to)
            .capabilities.borrow<&{{FungibleToken.Receiver}}>(/public/flowTokenReceiver)
            ?? panic("Could not borrow receiver reference")
        receiverRef.deposit(from: <-self.sentVault)
    }}
}}
""",
    "create_account": """
transaction(publicKey: String) {{
    prepare(signer: auth(BorrowValue) &Account) {{
        let key = PublicKey(
            publicKey: publicKey.decodeHex(),
            signatureAlgorithm: SignatureAlgorithm.ECDSA_P256
        )
        let account = Account(payer: signer)
        account.keys.add(
            publicKey: key,
            hashAlgorithm: HashAlgorithm.SHA3_256,
            weight: 1000.0
        )
    }}
}}
""",
    "deploy_contract": """
transaction(name: String, code: String) {{
    prepare(signer: auth(AddContract) &Account) {{
        signer.contracts.add(name: name, code: code.decodeHex())
    }}
}}
""",
}

# Network addresses for template substitution
NETWORK_ADDRS = {
    "mainnet": {"fungible_token": "0xf233dcee88fe0abe", "flow_token": "0x1654653399040a61"},
    "testnet": {"fungible_token": "0x9a0766d93b6608b7", "flow_token": "0x7e60df042a9c0868"},
    "emulator": {"fungible_token": "0xee82856bf20e2aa6", "flow_token": "0x0ae53cb6e3f42a79"},
}


def main():
    parser = argparse.ArgumentParser(description="Flow transaction utility")
    sub = parser.add_subparsers(dest="command")

    # Send command
    send_p = sub.add_parser("send", help="Send a transaction")
    send_p.add_argument("--network", "-n", default="testnet")
    send_p.add_argument("--signer", "-s", required=True, help="Account name from flow.json")
    send_p.add_argument("--cadence", "-c", help="Inline Cadence code")
    send_p.add_argument("--file", "-f", help="Path to .cdc file")
    send_p.add_argument("--args", help="JSON array of arguments")
    send_p.add_argument("--gas-limit", type=int, default=1000)

    # Status command
    status_p = sub.add_parser("status", help="Check transaction status")
    status_p.add_argument("tx_id")
    status_p.add_argument("--network", "-n", default="testnet")

    # Template command
    tmpl_p = sub.add_parser("template", help="Use a built-in transaction template")
    tmpl_p.add_argument("name", choices=TEMPLATES.keys())
    tmpl_p.add_argument("--network", "-n", default="testnet")
    tmpl_p.add_argument("--signer", "-s", required=True)
    tmpl_p.add_argument("--args", help="JSON array of arguments")
    tmpl_p.add_argument("--gas-limit", type=int, default=1000)

    args = parser.parse_args()

    if args.command == "send":
        result = send_transaction(
            network=args.network, signer=args.signer,
            cadence=args.cadence, file=args.file,
            args_json=args.args, gas_limit=args.gas_limit,
        )
    elif args.command == "status":
        result = get_tx_status(args.network, args.tx_id)
    elif args.command == "template":
        addrs = NETWORK_ADDRS.get(args.network, NETWORK_ADDRS["testnet"])
        cadence_code = TEMPLATES[args.name].format(**addrs)
        result = send_transaction(
            network=args.network, signer=args.signer,
            cadence=cadence_code, args_json=args.args,
            gas_limit=args.gas_limit,
        )
    else:
        parser.print_help()
        sys.exit(1)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
