#!/usr/bin/env python3
"""
Flow Blockchain Query Utility

Execute Cadence scripts (read-only queries) against Flow networks.
Supports mainnet, testnet, and local emulator.

Usage:
    python3 flow_query.py --network testnet --script "access(all) fun main(): String { return \"hello\" }"
    python3 flow_query.py --network mainnet --address 0x1654653399040a61 --query balance
    python3 flow_query.py --network testnet --address 0x7e60df042a9c0868 --query account
    python3 flow_query.py --network mainnet --address 0x5ec90e3dcf0067c4 --query keys
"""

import argparse
import json
import subprocess
import sys
import urllib.request
import urllib.error

NETWORKS = {
    "mainnet": {
        "rest": "https://rest-mainnet.onflow.org",
        "grpc": "access.mainnet.nodes.onflow.org:9000",
        "evm_rpc": "https://mainnet.evm.nodes.onflow.org",
        "evm_chain_id": 747,
        "explorer": "https://www.flowscan.io",
        "evm_explorer": "https://evm.flowscan.io",
        "fungible_token": "0xf233dcee88fe0abe",
        "flow_token": "0x1654653399040a61",
        "nft": "0x1d7e57aa55817448",
    },
    "testnet": {
        "rest": "https://rest-testnet.onflow.org",
        "grpc": "access.devnet.nodes.onflow.org:9000",
        "evm_rpc": "https://testnet.evm.nodes.onflow.org",
        "evm_chain_id": 545,
        "explorer": "https://testnet.flowscan.io",
        "evm_explorer": "https://evm-testnet.flowscan.io",
        "fungible_token": "0x9a0766d93b6608b7",
        "flow_token": "0x7e60df042a9c0868",
        "nft": "0x631e88ae7f1d7c20",
        "faucet": "https://testnet-faucet.onflow.org",
    },
    "emulator": {
        "rest": "http://localhost:8888",
        "grpc": "localhost:3569",
        "evm_rpc": "http://localhost:8545",
        "evm_chain_id": 646,
        "fungible_token": "0xee82856bf20e2aa6",
        "flow_token": "0x0ae53cb6e3f42a79",
        "nft": "0xf8d6e0586b0a20c7",
    },
}

# Built-in Cadence scripts for common queries
SCRIPTS = {
    "balance": """
import FungibleToken from {fungible_token}
import FlowToken from {flow_token}

access(all) fun main(address: Address): UFix64 {{
    let account = getAccount(address)
    let vaultRef = account.capabilities.borrow<&{{FungibleToken.Balance}}>(
        /public/flowTokenBalance
    )
    return vaultRef?.balance ?? 0.0
}}
""",
    "account": """
access(all) struct AccountInfo {{
    access(all) let address: Address
    access(all) let balance: UFix64
    access(all) let availableBalance: UFix64
    access(all) let storageUsed: UInt64
    access(all) let storageCapacity: UInt64
    access(all) let keyCount: Int

    init(
        address: Address,
        balance: UFix64,
        availableBalance: UFix64,
        storageUsed: UInt64,
        storageCapacity: UInt64,
        keyCount: Int
    ) {{
        self.address = address
        self.balance = balance
        self.availableBalance = availableBalance
        self.storageUsed = storageUsed
        self.storageCapacity = storageCapacity
        self.keyCount = keyCount
    }}
}}

access(all) fun main(address: Address): AccountInfo {{
    let account = getAccount(address)
    return AccountInfo(
        address: address,
        balance: account.balance,
        availableBalance: account.availableBalance,
        storageUsed: account.storage.used,
        storageCapacity: account.storage.capacity,
        keyCount: account.keys.count
    )
}}
""",
    "block": """
access(all) fun main(): UInt64 {{
    return getCurrentBlock().height
}}
""",
}


def run_flow_cli(args: list[str], stdin_data: str = None) -> dict:
    """Execute a flow CLI command and return parsed output."""
    cmd = ["flow"] + args
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30,
            input=stdin_data
        )
        if result.returncode != 0:
            return {"error": result.stderr.strip(), "success": False}
        return {"output": result.stdout.strip(), "success": True}
    except FileNotFoundError:
        return {"error": "Flow CLI not installed. Install: sudo sh -ci \"$(curl -fsSL https://raw.githubusercontent.com/onflow/flow-cli/master/install.sh)\"", "success": False}
    except subprocess.TimeoutExpired:
        return {"error": "Command timed out after 30s. Try using 'flow accounts get <address> --network <network>' directly.", "success": False}


def _fetch_keys_rest(network: str, address: str) -> list:
    """Fetch structured key data from the Flow REST API.

    Hits /v1/accounts/{address}/keys which returns an array of objects
    with index, public_key, signing_algorithm, hashing_algorithm,
    weight, sequence_number, and revoked fields.
    """
    # Normalise address — REST API expects no 0x prefix
    addr = address.lstrip("0x")
    rest_url = NETWORKS[network]["rest"]
    url = f"{rest_url}/v1/accounts/{addr}/keys?expand=keys"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError, OSError) as e:
        return []  # caller will try fallback

    # REST API returns {"keys": [...]} or a bare array
    keys_raw = data if isinstance(data, list) else data.get("keys", [])
    key_details = []
    for k in keys_raw:
        if not isinstance(k, dict):
            continue
        # REST API field names use snake_case
        weight = str(k.get("weight", k.get("Weight", "0")))
        sig_raw = k.get("signing_algorithm", k.get("signAlgo", k.get("sigAlgo", "")))
        # Normalise algorithm names
        if "secp256k1" in str(sig_raw).lower() or sig_raw == "2":
            sig_algo = "secp256k1"
        elif "p256" in str(sig_raw).lower() or sig_raw == "1":
            sig_algo = "P256"
        else:
            sig_algo = str(sig_raw)
        hash_raw = k.get("hashing_algorithm", k.get("hashAlgo", ""))
        if "sha3_256" in str(hash_raw).lower() or hash_raw == "1":
            hash_algo = "SHA3_256"
        elif "sha2_256" in str(hash_raw).lower() or hash_raw == "3":
            hash_algo = "SHA2_256"
        else:
            hash_algo = str(hash_raw)
        pub_key = str(k.get("public_key", k.get("publicKey", "")))
        key_details.append({
            "index": k.get("index"),
            "publicKey": pub_key[:16] + "..." if len(pub_key) > 16 else pub_key,
            "weight": weight,
            "signAlgo": sig_algo,
            "hashAlgo": hash_algo,
            "revoked": k.get("revoked", False),
            "sequenceNumber": k.get("sequence_number", k.get("sequenceNumber", 0)),
            "canSignAlone": weight == "1000",
        })
    return key_details


def query_balance(network: str, address: str) -> dict:
    """Query FLOW token balance for an address."""
    import tempfile, os
    net = NETWORKS[network]
    script = SCRIPTS["balance"].format(**net)
    tmpfile = tempfile.NamedTemporaryFile(mode="w", suffix=".cdc", delete=False)
    try:
        tmpfile.write(script)
        tmpfile.flush()
        tmpfile.close()
        result = run_flow_cli([
            "scripts", "execute", "--network", network,
            "--args-json", json.dumps([{"type": "Address", "value": address}]),
            tmpfile.name
        ])
        return result
    finally:
        os.unlink(tmpfile.name)


def query_account(network: str, address: str) -> dict:
    """Query account info including keys with weights.

    Uses Flow CLI for account-level data (balance, storage, contracts)
    and the REST API /v1/accounts/{address}/keys for structured key detail.
    """
    result = run_flow_cli(["accounts", "get", address, "--network", network, "-o", "json"])
    if not result["success"]:
        return result

    try:
        parsed = json.loads(result["output"])
    except json.JSONDecodeError:
        return result

    result["parsed"] = parsed

    # Get structured key data from REST API (reliable source for weights)
    key_summary = _fetch_keys_rest(network, address)

    # If REST failed, report key count from CLI but note lack of detail
    if not key_summary:
        keys_raw = parsed.get("keys", [])
        result["keys"] = []
        result["keyCount"] = len(keys_raw)
        result["note"] = "Key weight detail unavailable. Use --query keys to retry via REST API."
    else:
        result["keys"] = key_summary
        result["keyCount"] = len(key_summary)
        result["fullWeightKeys"] = sum(1 for k in key_summary if k.get("canSignAlone"))
        result["halfWeightKeys"] = sum(1 for k in key_summary if not k.get("canSignAlone") and not k.get("revoked"))
    return result


def query_keys(network: str, address: str) -> dict:
    """Query account keys with full detail (weight, algo, revocation status).

    Hits the REST API /v1/accounts/{address}/keys endpoint which returns
    structured key objects with weight, signing_algorithm, hashing_algorithm,
    and revoked fields.
    """
    key_details = _fetch_keys_rest(network, address)

    if not key_details:
        return {
            "success": False,
            "error": f"Could not fetch key data from REST API at {NETWORKS[network]['rest']}. "
                     f"Try: curl {NETWORKS[network]['rest']}/v1/accounts/{address.lstrip('0x')}/keys",
        }

    full_weight = sum(1 for k in key_details if k["canSignAlone"])
    half_weight = sum(1 for k in key_details if not k["canSignAlone"] and not k["revoked"])
    revoked_count = sum(1 for k in key_details if k["revoked"])
    return {
        "success": True,
        "address": address,
        "totalKeys": len(key_details),
        "fullWeightKeys": full_weight,
        "halfWeightKeys": half_weight,
        "revokedKeys": revoked_count,
        "keys": key_details,
    }


def query_block(network: str) -> dict:
    """Query latest block."""
    result = run_flow_cli(["blocks", "get", "latest", "--network", network, "-o", "json"])
    if result["success"]:
        try:
            result["parsed"] = json.loads(result["output"])
        except json.JSONDecodeError:
            pass
    return result


def execute_script(network: str, script: str, args_json: str = None) -> dict:
    """Execute arbitrary Cadence script."""
    import tempfile, os
    cmd = ["scripts", "execute", "--network", network]
    if args_json:
        cmd.extend(["--args-json", args_json])
    tmpfile = tempfile.NamedTemporaryFile(mode="w", suffix=".cdc", delete=False)
    try:
        tmpfile.write(script)
        tmpfile.flush()
        tmpfile.close()
        cmd.append(tmpfile.name)
        return run_flow_cli(cmd)
    finally:
        os.unlink(tmpfile.name)


def get_network_info(network: str) -> dict:
    """Return network configuration."""
    if network not in NETWORKS:
        return {"error": f"Unknown network: {network}. Use: {list(NETWORKS.keys())}"}
    return {"network": network, "config": NETWORKS[network]}


def main():
    parser = argparse.ArgumentParser(description="Flow blockchain query utility")
    parser.add_argument("--network", "-n", default="testnet", choices=NETWORKS.keys())
    parser.add_argument("--address", "-a", help="Flow address to query")
    parser.add_argument("--query", "-q", choices=["balance", "account", "keys", "block", "info"],
                        help="Built-in query type")
    parser.add_argument("--script", "-s", help="Custom Cadence script to execute")
    parser.add_argument("--args", help="JSON arguments for script")
    args = parser.parse_args()

    if args.query == "info" or (not args.query and not args.script):
        result = get_network_info(args.network)
    elif args.query == "balance":
        if not args.address:
            print("Error: --address required for balance query", file=sys.stderr)
            sys.exit(1)
        result = query_balance(args.network, args.address)
    elif args.query == "account":
        if not args.address:
            print("Error: --address required for account query", file=sys.stderr)
            sys.exit(1)
        result = query_account(args.network, args.address)
    elif args.query == "keys":
        if not args.address:
            print("Error: --address required for keys query", file=sys.stderr)
            sys.exit(1)
        result = query_keys(args.network, args.address)
    elif args.query == "block":
        result = query_block(args.network)
    elif args.script:
        result = execute_script(args.network, args.script, args.args)
    else:
        parser.print_help()
        sys.exit(1)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
