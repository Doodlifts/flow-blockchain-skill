---
name: flow-blockchain
description: |
  Full-stack Flow blockchain development. Build complete dApps, deploy contracts, and automate on Flow — the consumer DeFi L1 with native scheduled transactions, composable Flow Actions, and sub-second finality. Use when building: React/Next.js frontends with Flow React SDK, Cadence smart contracts (FT, NFT, custom), Solidity on Flow EVM, DeFi automation with Flow Actions and Scheduled Transactions, agent wallets (multi-key, hybrid custody, gasless), cross-VM apps bridging Cadence and EVM, x402 agent-to-agent payments, or any Flow application from scaffold to mainnet deployment.
  TRIGGERS: Flow, Cadence, Flow EVM, FLOW token, Flow Actions, Scheduled Transactions, Forte, FlowToken, FungibleToken, NonFungibleToken, MetadataViews, Flow DeFi, consumer DeFi, Flow account, Flow CLI, FCL, React SDK, cross-VM bridge, x402, agent payments, thirdweb, flow init, flow deploy, flow test
metadata:
  version: 1.0.0
  category: Finance & Crypto
  author: Flow Foundation
  homepage: https://developers.flow.com
  openclaw:
    emoji: "\U0001F30A"
    os:
      - macos
      - linux
    requires:
      bins:
        - flow
        - node
        - python3
        - curl
      env: []
    install:
      - name: Flow CLI
        cmd: 'sudo sh -ci "$(curl -fsSL https://raw.githubusercontent.com/onflow/flow-cli/master/install.sh)"'
        check: flow version
      - name: Flow React SDK (includes FCL)
        cmd: npm install @onflow/react-sdk
        check: node -e "require('@onflow/react-sdk')"
      - name: FCL (Flow Client Library)
        cmd: npm install @onflow/fcl @onflow/typedefs
        check: node -e "require('@onflow/fcl')"
      - name: thirdweb SDK (x402 payments)
        cmd: npm install thirdweb
        check: node -e "require('thirdweb')"
      - name: Python requests
        cmd: pip install requests --break-system-packages
        check: python3 -c "import requests"
---

# Flow Blockchain Development Skill

Build full-stack apps, deploy contracts, and automate on Flow — the consumer DeFi L1 with native on-chain scheduling, composable Actions, and agent-native account architecture.

## Why Flow

Flow has unique properties that make it purpose-built for modern app development and autonomous agent workflows:

- **Scheduled Transactions**: Native on-chain cron. Agents schedule future execution without off-chain keepers or bots. Self-rescheduling enables persistent automation.
- **Flow Actions**: Atomic multi-step DeFi in one transaction. Compose swap + stake + compound atomically.
- **Gasless Transactions**: Payer role separation means agents can operate with zero FLOW balance (sponsor pays).
- **Hybrid Custody**: Agent runs as child account, user maintains parent oversight. Revocable at any time.
- **Sub-second finality**: ~4s soft, ~10s hard. Ideal for high-frequency agent micro-interactions.
- **Native VRF**: Protocol-level randomness, no oracle fees.
- **MEV Resistance**: No frontrunning or sandwich attacks on agent transactions.
- **AI-Friendly Errors**: Cadence compiler errors designed for AI agent self-correction.
- **Pre/Post Conditions**: Transaction safety guarantees — agent declares expected outcomes, protocol enforces.
- **x402 Payments (via thirdweb)**: Agents pay for services autonomously via HTTP 402. USDC settles in ~1-2s on Flow EVM, near-zero gas.

## Quick Start

### 1. Install Flow CLI

```bash
# macOS/Linux
sudo sh -ci "$(curl -fsSL https://raw.githubusercontent.com/onflow/flow-cli/master/install.sh)"

# Verify
flow version
```

### 2. Initialize a Project

```bash
flow init  # Creates flow.json with network config
```

### 3. Query the Network

```bash
# Get account info
flow accounts get 0x1654653399040a61 --network mainnet

# Execute a script (read-only, free)
flow scripts execute my_script.cdc --network testnet

# Get latest block
flow blocks get latest --network mainnet
```

### 4. Send a Transaction

```bash
flow transactions send transfer.cdc \
  --args-json '[{"type":"UFix64","value":"10.0"},{"type":"Address","value":"0x01cf0e2f2f715450"}]' \
  --signer testnet-account \
  --network testnet
```

## Network Configuration (Quick Reference)

| | Mainnet | Testnet |
|---|---|---|
| **Cadence REST** | `https://rest-mainnet.onflow.org` | `https://rest-testnet.onflow.org` |
| **EVM RPC** | `https://mainnet.evm.nodes.onflow.org` | `https://testnet.evm.nodes.onflow.org` |
| **EVM Chain ID** | `747` | `545` |
| **Explorer** | `flowscan.io` | `testnet.flowscan.io` |
| **EVM Explorer** | `evm.flowscan.io` | `evm-testnet.flowscan.io` |
| **Faucet** | — | `testnet-faucet.onflow.org` |

For full config (gRPC endpoints, core contract addresses, flow.json setup): read [references/network-config.md](references/network-config.md).

## Core Workflows

### Building a Flow App (Scaffold → Test → Deploy)

For project setup (`flow init`), flow.json configuration, the local emulator, Cadence testing framework, contract deployment (emulator → testnet → mainnet), contract upgrade rules, FungibleToken and NonFungibleToken standards with MetadataViews, full-stack React integration patterns, transaction status handling, event-driven architecture, and the complete Flow CLI command reference: read [references/app-development.md](references/app-development.md).

Quick start for a new app:
```bash
flow init my-app && cd my-app       # Scaffold project + flow.json
flow emulator start                  # Start local blockchain (Terminal 1)
flow project deploy                  # Deploy contracts locally (Terminal 2)
flow test --cover                    # Run tests with coverage
flow project deploy --network=testnet  # Ship to testnet
flow project deploy --network=mainnet  # Ship to production
```

### Writing Cadence Contracts

For Cadence language syntax, resource model, contract/transaction/script structure, access control, events, token patterns, and account storage: read [references/cadence-patterns.md](references/cadence-patterns.md).

Key things to remember:
- Resources use `@` prefix and `<-` move operator (cannot copy)
- Transactions have 4 phases: `prepare` → `pre` → `execute` → `post`
- Three signing roles: proposer, authorizer, payer (enables gasless tx)
- Use `pre`/`post` conditions for agent transaction safety
- All accounts are natively smart accounts (no ERC-4337 needed)

### Using SDKs (React SDK, FCL, Go, Python, EVM tools)

For the React SDK (`@onflow/react-sdk`) with hooks like `useFlowQuery`, `useFlowMutate`, cross-VM hooks (`useCrossVmBatchTransaction`), FCL JavaScript setup, query/mutate patterns, authentication, event subscription, Go SDK, Python SDK, and EVM tooling (ethers/viem/wagmi): read [references/sdk-and-fcl.md](references/sdk-and-fcl.md).

The React SDK is recommended for React/Next.js apps — it wraps FCL in idiomatic hooks with built-in caching via `@tanstack/react-query` and is specifically designed to be AI-friendly.

Quick FCL pattern:
```javascript
import * as fcl from "@onflow/fcl";
fcl.config({ "accessNode.api": "https://rest-testnet.onflow.org", "flow.network": "testnet" });

// Read (free)
const result = await fcl.query({ cadence: `access(all) fun main(): String { return "hello" }` });

// Write (costs gas)
const txId = await fcl.mutate({ cadence: txCode, args: (arg, t) => [...], limit: 1000 });
await fcl.tx(txId).onceSealed();
```

### DeFi Automation, Scheduled Transactions & Flow Actions

For Flow Actions primitives (source/sink/swapper/flasher/oracle), Scheduled Transaction patterns, agent automation patterns (heartbeat, hierarchy, DeFi autopilot), DeFi ecosystem protocols, cross-VM bridge, and native VRF: read [references/defi-and-automation.md](references/defi-and-automation.md).

### Flow EVM & Cross-VM Bridge

For deploying Solidity on Flow EVM, Cadence Owned Accounts (COAs), calling EVM from Cadence (`EVM.run`), cross-VM token bridging (FT↔ERC-20, NFT↔ERC-721), Cadence Arch precompile (VRF + block height from Solidity), batched atomic EVM transactions, cross-VM app development (wagmi/viem/RainbowKit), and gasless EVM patterns: read [references/evm-and-cross-vm.md](references/evm-and-cross-vm.md).

Key concepts:
- **COA** (Cadence Owned Account): Cadence resource that owns an EVM address — the bridge between VMs
- Multiple EVM calls execute atomically in one Cadence transaction (approve + swap + stake in one click)
- Cadence Arch precompile at `0x0000000000000000000000010000000000000001` gives Solidity access to Flow VRF and block height
- VM Bridge moves tokens between Cadence and EVM permissionlessly and atomically

### Account Linking & Agent Sub-Accounts

For HybridCustody architecture, entitlements deep-dive, capabilities and capability controllers, agent sub-account with allowance patterns, CapabilityFactory/CapabilityFilter, and async linking: read [references/account-linking-agents.md](references/account-linking-agents.md).

This is the core pattern for agent hierarchies:
```
Controller Agent (Parent)
  ├── DeFi Agent (Child) — can: withdraw tokens, swap (restricted by CapabilityFilter)
  ├── Monitor Agent (Child) — can: read state only (no withdraw entitlements)
  └── NFT Agent (Child) — can: mint/transfer NFTs (no token access)
```

Each child gets: dedicated account, funded allowance, COA for EVM, scheduled heartbeat, restricted capabilities — all revocable by parent.

### Account Management

For multi-key accounts, walletless onboarding, WebAuthn/passkeys, and general agent account patterns: read [references/account-model.md](references/account-model.md).

### Agent Key Security

Agents holding private keys is inherently risky. Flow provides six layers of defense — from key-level protections to protocol-level guarantees — that can be combined for defense-in-depth.

For full implementation details, five security options with Cadence code, recommended configurations by risk level, and a deployment checklist: read [references/agent-security.md](references/agent-security.md).

**Five security options (combinable):**

| Option | What It Does | Best For |
|---|---|---|
| **Weighted Multi-Key** | Agent key weight < 1000, can't act alone. Human override at 1000. | All agents (start here) |
| **Passkey / WebAuthn** | High-value ops require biometric co-sign (Secure Enclave). Key never leaves device. | User-facing agents |
| **Capability-Scoped** | Issue narrow capabilities with specific entitlements. Instant revocation via controllers. | Least-privilege agents |
| **Child Account (HybridCustody)** | Isolate agent in child account with funded allowance. Parent can drain/revoke instantly. | DeFi agents |
| **Time-Bound Keys** | Rotate agent keys on schedule. Transactions expire after ~10 min automatically. | Long-running agents |

**Recommended starting configuration:**
```
Key 0: Agent key      — weight 500  (cannot sign alone)
Key 1: Human key      — weight 1000 (full override, can revoke agent)
Setup: Child account + CapabilityFilter + spending caps
```

**Free protocol-level protections (always active):**
- MEV immunity (validators can't frontrun agent transactions)
- Reentrancy immunity (Cadence resource model prevents it by design)
- Replay protection (sequence numbers, one-time use)
- Transaction expiration (~10 minutes, old agent payloads auto-invalidate)

### x402: Agent-to-Agent Payments

x402 is the HTTP 402 "Payment Required" protocol — an open standard (by Coinbase) that lets agents pay for services autonomously via HTTP. Thirdweb operates x402 facilitators on Flow EVM.

For the full protocol flow, client/server SDK integration, agent economy patterns, and combining x402 with Scheduled Transactions and COAs: read [references/x402-agent-payments.md](references/x402-agent-payments.md).

How it works:
```
Agent → GET /api/data → 402 Payment Required → Agent signs USDC payment → retries → 200 OK + data
```

Key points:
- **No API keys or accounts needed** — agent pays per-request with USDC on Flow EVM
- **~1-2s settlement** — Flow EVM confirms payments almost instantly, near-zero gas
- **Transparent wrapper** — `wrapFetchWithPayment(fetch, client, wallet)` handles the full 402 cycle automatically
- **Agents can sell too** — your agent can charge other agents per-request for its services
- **Combines with Flow features** — Scheduled Transactions fire hourly, x402 pays for data, agent executes strategy autonomously

## Executable Scripts

These scripts wrap the Flow CLI and EVM RPC for common agent operations:

| Script | Purpose | Key Commands |
|---|---|---|
| `scripts/flow_query.py` | Query chain state (balance, account, block, custom scripts) | `--query balance --address 0x...` |
| `scripts/flow_tx.py` | Send transactions (inline or file), check status, use templates | `send --cadence "..." --signer acct` |
| `scripts/flow_evm.py` | Flow EVM interaction (balance, block, calls, gas, nonce, send, logs) | `balance 0x...`, `estimate`, `send` |

All scripts output JSON. Run with `--help` for full usage.

### Examples

```bash
# Query an account (Cadence)
python3 scripts/flow_query.py --network mainnet --address 0x1654653399040a61 --query account

# Get Flow EVM network info + tool configs
python3 scripts/flow_evm.py --network mainnet info

# Check EVM address balance and nonce
python3 scripts/flow_evm.py --network mainnet balance 0xYourAddress
python3 scripts/flow_evm.py --network mainnet nonce 0xYourAddress

# Estimate gas and get gas price
python3 scripts/flow_evm.py --network mainnet gasprice
python3 scripts/flow_evm.py --network mainnet estimate --to 0xContract --data 0xCalldata

# Send signed EVM transaction
python3 scripts/flow_evm.py --network mainnet send 0xSignedTxHex

# Get event logs from contract
python3 scripts/flow_evm.py --network mainnet logs --address 0xContract

# Send a FLOW transfer via Cadence template
python3 scripts/flow_tx.py template transfer_flow --network testnet --signer my-account \
  --args '[{"type":"UFix64","value":"1.0"},{"type":"Address","value":"0x01cf0e2f2f715450"}]'
```

## Agent-Specific Patterns

### Autonomous Agent on Flow (Recommended Architecture)

```
1. Create dedicated agent account (multi-key: agent key + human override)
2. Fund with FLOW or use sponsored/gasless transactions
3. Create COA for EVM access (one Cadence account = both VMs)
4. Deploy TransactionHandler for scheduled tasks
5. Schedule recurring execution (heartbeat, yield compound, etc.)
6. Link to parent account for human oversight (hybrid custody)
7. Parent can monitor, top-up, restrict, or revoke at any time
```

### Agent Hierarchy with Sub-Accounts

```cadence
// Parent spawns child agent with:
// - Funded FLOW allowance
// - Restricted capabilities (CapabilityFilter)
// - Own COA for EVM operations
// - Scheduled heartbeat for autonomous execution
// - HybridCustody link for parent oversight

// Parent can:
//   borrowAccount() → inspect child state
//   getCapability() → access child resources (within filter)
//   removeChild() → revoke all access
//   send FLOW → top up allowance
```

### Scheduled Transaction — Agent Heartbeat

```cadence
access(all) resource AgentHeartbeat: FlowTransactionScheduler.TransactionHandler {
    access(FlowTransactionScheduler.Execute) fun executeTransaction() {
        // Check instruction queue, execute pending tasks
        // Reschedule self for next interval
    }
}
```

### Cross-VM Agent (Cadence + EVM)

```cadence
// Single Cadence transaction that:
// 1. Withdraws tokens from Cadence vault
// 2. Bridges to EVM via VM Bridge
// 3. Approves + swaps on EVM DEX (atomic batch)
// 4. Bridges profits back to Cadence
// 5. All in one transaction, one signature, MEV-resistant
```

### Gasless Agent Operation

```
Agent account (authorizer) + Sponsor account (payer)
→ Agent signs transaction payload
→ Sponsor signs envelope and pays gas
→ Agent operates at zero cost
→ Works for both Cadence and EVM (via COA) transactions
```

## Error Handling & Troubleshooting

**Common Cadence errors agents encounter:**

| Error | Cause | Fix |
|---|---|---|
| `cannot move resource` | Tried to copy `@Resource` instead of move | Use `<-` move operator, not `=` |
| `unexpectedly found nil` | Forced unwrap (`!`) on nil value | Use `??` with panic message or optional binding |
| `pre condition failed` | Transaction pre-condition not met | Check balances/state before submitting |
| `insufficient weight` | Agent key weight too low to sign alone | Add co-signer or adjust key weights |
| `sequence number mismatch` | Stale proposal key nonce | Re-query sequence number before signing |
| `transaction expired` | TX submitted after ~10 min window | Rebuild with fresh reference block |

**EVM-specific errors:**

| Error | Cause | Fix |
|---|---|---|
| `EVM call failed` | Solidity revert in COA call | Check calldata encoding, gas limit, contract state |
| `insufficient funds` | COA balance too low for gas + value | Fund COA via Cadence vault or bridge |
| `nonce too low` | Stale nonce for EOA transactions | Use `eth_getTransactionCount` with "latest" |

**Best practices for agent transactions:**
- Always use `pre`/`post` conditions to declare expected outcomes
- Set explicit gas limits (don't rely on estimates for critical operations)
- Use `fcl.tx(txId).onceSealed()` or poll for sealed status before acting on results
- Store transaction IDs for audit trails
- Implement exponential backoff for transient RPC errors

## Key Links

- Flow Developer Portal: https://developers.flow.com
- Cadence Language Docs: https://cadence-lang.org/docs
- Flow CLI Reference: https://developers.flow.com/build/tools/flow-cli
- React SDK: https://developers.flow.com/build/tools/react-sdk
- React SDK Hooks: https://developers.flow.com/build/tools/react-sdk/hooks
- FCL JS SDK: https://developers.flow.com/build/tools/clients/fcl-js
- Flow Actions: https://developers.flow.com/blockchain-development-tutorials/forte/flow-actions
- Scheduled Transactions: https://developers.flow.com/blockchain-development-tutorials/forte/scheduled-transactions
- Testnet Faucet: https://testnet-faucet.onflow.org
- FlowScan Explorer: https://flowscan.io
- Flow Discord: https://discord.gg/flow
- x402 Standard: https://www.x402.org/
- thirdweb x402 on Flow: https://thirdweb.com/flow
- thirdweb Nexus (Agent Discovery): https://nexus.thirdweb.com/
