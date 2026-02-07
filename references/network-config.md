# Flow Network Configuration

## Table of Contents
- Mainnet (Cadence + EVM)
- Testnet (Cadence + EVM)
- Local Emulator
- Core Contract Addresses

## Mainnet — Cadence

| Field | Value |
|---|---|
| REST API | `https://rest-mainnet.onflow.org` |
| gRPC | `access.mainnet.nodes.onflow.org:9000` |
| Block Explorer | `https://www.flowscan.io` |
| Network Name | `mainnet` |

## Mainnet — EVM

| Field | Value |
|---|---|
| Chain ID | `747` (hex `0x2eb`) |
| RPC URL | `https://mainnet.evm.nodes.onflow.org` |
| WebSocket | `wss://mainnet.evm.nodes.onflow.org` |
| Block Explorer | `https://evm.flowscan.io` |
| Currency | FLOW |

## Testnet — Cadence

| Field | Value |
|---|---|
| REST API | `https://rest-testnet.onflow.org` |
| gRPC | `access.devnet.nodes.onflow.org:9000` |
| Block Explorer | `https://testnet.flowscan.io` |
| Faucet | `https://testnet-faucet.onflow.org` |
| Network Name | `testnet` |

## Testnet — EVM

| Field | Value |
|---|---|
| Chain ID | `545` (hex `0x221`) |
| RPC URL | `https://testnet.evm.nodes.onflow.org` |
| WebSocket | `wss://testnet.evm.nodes.onflow.org` |
| Block Explorer | `https://evm-testnet.flowscan.io` |
| Currency | FLOW |

## Local Emulator

```bash
# Install Flow CLI
sudo sh -ci "$(curl -fsSL https://raw.githubusercontent.com/onflow/flow-cli/master/install.sh)"

# Init project and start emulator
flow init
flow emulator
```

| Field | Value |
|---|---|
| REST API | `http://localhost:8888` |
| gRPC | `localhost:3569` |
| Admin Port | `http://localhost:8080` |
| Network Name | `emulator` |

## Core Contract Addresses — Mainnet

| Contract | Address |
|---|---|
| FungibleToken | `0xf233dcee88fe0abe` |
| NonFungibleToken | `0x1d7e57aa55817448` |
| FlowToken | `0x1654653399040a61` |
| MetadataViews | `0x1d7e57aa55817448` |
| FlowFees | `0xf919ee77447b7497` |
| FlowServiceAccount | `0xe467b9dd11fa00df` |
| EVM | `0xe467b9dd11fa00df` |

## Core Contract Addresses — Testnet

| Contract | Address |
|---|---|
| FungibleToken | `0x9a0766d93b6608b7` |
| NonFungibleToken | `0x631e88ae7f1d7c20` |
| FlowToken | `0x7e60df042a9c0868` |
| MetadataViews | `0x631e88ae7f1d7c20` |
| FlowFees | `0x912d5440f7e3769e` |
| FlowServiceAccount | `0x8c5303eaa26202d6` |
| EVM | `0x8c5303eaa26202d6` |

## Network-Specific Imports

Cadence transactions that import core contracts need different addresses per network. Two approaches:

**Approach 1: Use flow.json aliases (recommended)**

In `flow.json`, define import aliases so the same Cadence file works across networks:
```json
{
  "contracts": {
    "FungibleToken": {
      "aliases": {
        "mainnet": "0xf233dcee88fe0abe",
        "testnet": "0x9a0766d93b6608b7",
        "emulator": "0xee82856bf20e2aa6"
      }
    },
    "FlowToken": {
      "aliases": {
        "mainnet": "0x1654653399040a61",
        "testnet": "0x7e60df042a9c0868",
        "emulator": "0x0ae53cb6e3f42a79"
      }
    }
  }
}
```

Then in Cadence:
```cadence
import FungibleToken from "FungibleToken"
import FlowToken from "FlowToken"
```

The CLI resolves the alias to the correct address based on `--network`.

**Approach 2: Separate transaction files per network**

Keep `send_flow_mainnet.cdc` and `send_flow_testnet.cdc` with hardcoded addresses. Simpler but requires maintaining two files.

## Flow CLI Key Commands

```bash
flow init                          # Initialize project (with scaffolds)
flow emulator                      # Start local emulator
flow accounts create               # Create new account
flow accounts get <address>        # Get account info
flow deploy                        # Deploy contracts per flow.json
flow transactions send <file>      # Send a transaction
flow scripts execute <file>        # Run a read-only script
flow keys generate                 # Generate new key pair
flow blocks get latest             # Get latest block
flow events get <event_type>       # Query events
flow test <file>_test.cdc          # Run Cadence tests
```

## flow.json Configuration

```json
{
  "networks": {
    "mainnet": "access.mainnet.nodes.onflow.org:9000",
    "testnet": "access.devnet.nodes.onflow.org:9000",
    "emulator": "127.0.0.1:3569"
  },
  "accounts": {
    "emulator-account": {
      "address": "f8d6e0586b0a20c7",
      "key": "<private-key>"
    },
    "testnet-account": {
      "address": "<address>",
      "key": {
        "type": "file",
        "location": "testnet-account.pkey"
      }
    },
    "mainnet-human": {
      "address": "<address>",
      "key": {
        "type": "file",
        "location": "mainnet-human.pkey"
      }
    }
  },
  "deployments": {
    "testnet": {
      "testnet-account": ["MyContract"]
    },
    "emulator": {
      "emulator-account": ["MyContract"]
    }
  }
}
```
