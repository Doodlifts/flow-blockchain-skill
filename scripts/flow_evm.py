#!/usr/bin/env python3
"""
Flow EVM Interaction Utility

Interact with Flow's EVM environment using standard Ethereum JSON-RPC.
Works with any EVM-compatible tools (ethers, web3, etc.) but this script
provides a standalone Python interface.

Usage:
    python3 flow_evm.py --network mainnet balance 0xYourAddress
    python3 flow_evm.py --network testnet block
    python3 flow_evm.py --network mainnet call --to 0xContract --data 0xCalldata
    python3 flow_evm.py --network testnet chainid
    python3 flow_evm.py info --network mainnet

Requires: requests (pip install requests --break-system-packages)
"""

import argparse
import json
import sys

try:
    import requests
except ImportError:
    print("Install requests: pip install requests --break-system-packages", file=sys.stderr)
    sys.exit(1)


EVM_NETWORKS = {
    "mainnet": {
        "rpc": "https://mainnet.evm.nodes.onflow.org",
        "ws": "wss://mainnet.evm.nodes.onflow.org",
        "chain_id": 747,
        "explorer": "https://evm.flowscan.io",
        "currency": "FLOW",
    },
    "testnet": {
        "rpc": "https://testnet.evm.nodes.onflow.org",
        "ws": "wss://testnet.evm.nodes.onflow.org",
        "chain_id": 545,
        "explorer": "https://evm-testnet.flowscan.io",
        "currency": "FLOW",
    },
}


def rpc_call(network: str, method: str, params: list = None) -> dict:
    """Make an Ethereum JSON-RPC call to Flow EVM."""
    config = EVM_NETWORKS.get(network)
    if not config:
        return {"error": f"Unknown network: {network}. Use: {list(EVM_NETWORKS.keys())}"}

    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params or [],
        "id": 1,
    }

    try:
        resp = requests.post(config["rpc"], json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            return {"success": False, "error": data["error"]}
        return {"success": True, "result": data.get("result")}
    except requests.RequestException as e:
        return {"success": False, "error": str(e)}


def get_balance(network: str, address: str) -> dict:
    """Get ETH-denominated balance (in wei) for an EVM address on Flow."""
    result = rpc_call(network, "eth_getBalance", [address, "latest"])
    if result.get("success") and result.get("result"):
        wei = int(result["result"], 16)
        flow = wei / 1e18
        result["balance_wei"] = wei
        result["balance_flow"] = flow
    return result


def get_block(network: str) -> dict:
    """Get latest block info."""
    return rpc_call(network, "eth_getBlockByNumber", ["latest", False])


def get_chain_id(network: str) -> dict:
    """Get chain ID."""
    result = rpc_call(network, "eth_chainId")
    if result.get("success") and result.get("result"):
        result["chain_id_decimal"] = int(result["result"], 16)
    return result


def eth_call(network: str, to: str, data: str) -> dict:
    """Execute a read-only contract call."""
    return rpc_call(network, "eth_call", [{"to": to, "data": data}, "latest"])


def get_nonce(network: str, address: str) -> dict:
    """Get transaction count (nonce) for an address."""
    result = rpc_call(network, "eth_getTransactionCount", [address, "latest"])
    if result.get("success") and result.get("result"):
        result["nonce"] = int(result["result"], 16)
    return result


def estimate_gas(network: str, to: str, data: str = "0x", value: str = "0x0", from_addr: str = None) -> dict:
    """Estimate gas for a transaction."""
    tx = {"to": to, "data": data, "value": value}
    if from_addr:
        tx["from"] = from_addr
    result = rpc_call(network, "eth_estimateGas", [tx])
    if result.get("success") and result.get("result"):
        result["gas_estimate"] = int(result["result"], 16)
    return result


def get_gas_price(network: str) -> dict:
    """Get current gas price in wei."""
    result = rpc_call(network, "eth_gasPrice")
    if result.get("success") and result.get("result"):
        wei = int(result["result"], 16)
        result["gas_price_wei"] = wei
        result["gas_price_gwei"] = wei / 1e9
    return result


def send_raw_transaction(network: str, signed_tx: str) -> dict:
    """Submit a signed transaction."""
    return rpc_call(network, "eth_sendRawTransaction", [signed_tx])


def get_logs(network: str, address: str = None, from_block: str = "latest", to_block: str = "latest",
             topics: list = None) -> dict:
    """Get event logs matching filter."""
    filter_obj = {"fromBlock": from_block, "toBlock": to_block}
    if address:
        filter_obj["address"] = address
    if topics:
        filter_obj["topics"] = topics
    return rpc_call(network, "eth_getLogs", [filter_obj])


def get_tx_receipt(network: str, tx_hash: str) -> dict:
    """Get transaction receipt."""
    return rpc_call(network, "eth_getTransactionReceipt", [tx_hash])


def get_code(network: str, address: str) -> dict:
    """Get contract bytecode at address."""
    result = rpc_call(network, "eth_getCode", [address, "latest"])
    if result.get("success"):
        code = result.get("result", "0x")
        result["is_contract"] = len(code) > 2
        result["code_size"] = (len(code) - 2) // 2 if len(code) > 2 else 0
    return result


def get_network_info(network: str) -> dict:
    """Get network configuration."""
    config = EVM_NETWORKS.get(network)
    if not config:
        return {"error": f"Unknown network: {network}"}

    return {
        "network": network,
        "config": config,
        "metamask_config": {
            "chainId": hex(config["chain_id"]),
            "chainName": f"Flow EVM {'Mainnet' if network == 'mainnet' else 'Testnet'}",
            "nativeCurrency": {"name": "FLOW", "symbol": "FLOW", "decimals": 18},
            "rpcUrls": [config["rpc"]],
            "blockExplorerUrls": [config["explorer"]],
        },
        "hardhat_config": f"""
// hardhat.config.js
module.exports = {{
  networks: {{
    flowEVM: {{
      url: "{config['rpc']}",
      chainId: {config['chain_id']},
      accounts: ["0xYOUR_PRIVATE_KEY"],
    }},
  }},
}};""",
        "foundry_config": f"""
# foundry.toml
[rpc_endpoints]
flow_evm = "{config['rpc']}"

# Deploy: forge create --rpc-url flow_evm MyContract
# Verify: forge verify-contract --chain {config['chain_id']} <address> MyContract
""",
    }


def main():
    parser = argparse.ArgumentParser(description="Flow EVM interaction utility")
    parser.add_argument("--network", "-n", default="mainnet", choices=EVM_NETWORKS.keys())
    sub = parser.add_subparsers(dest="command")

    # Balance
    bal_p = sub.add_parser("balance", help="Get address balance")
    bal_p.add_argument("address")

    # Block
    sub.add_parser("block", help="Get latest block")

    # Chain ID
    sub.add_parser("chainid", help="Get chain ID")

    # Contract call
    call_p = sub.add_parser("call", help="Read-only contract call")
    call_p.add_argument("--to", required=True)
    call_p.add_argument("--data", required=True)

    # TX receipt
    receipt_p = sub.add_parser("receipt", help="Get transaction receipt")
    receipt_p.add_argument("tx_hash")

    # Contract code
    code_p = sub.add_parser("code", help="Get contract code")
    code_p.add_argument("address")

    # Nonce
    nonce_p = sub.add_parser("nonce", help="Get transaction count (nonce)")
    nonce_p.add_argument("address")

    # Gas price
    sub.add_parser("gasprice", help="Get current gas price")

    # Gas estimate
    gas_p = sub.add_parser("estimate", help="Estimate gas for transaction")
    gas_p.add_argument("--to", required=True)
    gas_p.add_argument("--data", default="0x")
    gas_p.add_argument("--value", default="0x0")
    gas_p.add_argument("--from", dest="from_addr")

    # Send raw transaction
    send_p = sub.add_parser("send", help="Send signed raw transaction")
    send_p.add_argument("signed_tx", help="Hex-encoded signed transaction")

    # Event logs
    logs_p = sub.add_parser("logs", help="Get event logs")
    logs_p.add_argument("--address", help="Contract address to filter")
    logs_p.add_argument("--from-block", default="latest")
    logs_p.add_argument("--to-block", default="latest")
    logs_p.add_argument("--topic", action="append", dest="topics", help="Topic filter (repeatable)")

    # Network info
    sub.add_parser("info", help="Get network config (MetaMask, Hardhat, Foundry)")

    args = parser.parse_args()

    if args.command == "balance":
        result = get_balance(args.network, args.address)
    elif args.command == "block":
        result = get_block(args.network)
    elif args.command == "chainid":
        result = get_chain_id(args.network)
    elif args.command == "call":
        result = eth_call(args.network, args.to, args.data)
    elif args.command == "receipt":
        result = get_tx_receipt(args.network, args.tx_hash)
    elif args.command == "code":
        result = get_code(args.network, args.address)
    elif args.command == "nonce":
        result = get_nonce(args.network, args.address)
    elif args.command == "gasprice":
        result = get_gas_price(args.network)
    elif args.command == "estimate":
        result = estimate_gas(args.network, args.to, args.data, args.value, args.from_addr)
    elif args.command == "send":
        result = send_raw_transaction(args.network, args.signed_tx)
    elif args.command == "logs":
        result = get_logs(args.network, args.address, getattr(args, 'from_block', 'latest'),
                          args.to_block, args.topics)
    elif args.command == "info":
        result = get_network_info(args.network)
    else:
        parser.print_help()
        sys.exit(1)

    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
