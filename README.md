# Flow Blockchain Skill for OpenClaw

An OpenClaw skill that turns your AI agent into a full-stack Flow developer — from scaffolding a project to deploying to mainnet, plus DeFi automation, agent wallets, and x402 payments.

## What It Does

This skill teaches OpenClaw agents how to build complete Flow applications and automate on-chain. Once installed, your agent can:

**Build Full-Stack Flow Apps**
- Scaffold projects with `flow init`, configure `flow.json`, manage dependencies
- Build React/Next.js frontends using the Flow React SDK (`@onflow/react-sdk`) with hooks like `useFlowQuery`, `useFlowMutate`, and cross-VM hooks
- Write and run Cadence tests with coverage (`flow test --cover`)
- Deploy contracts to emulator → testnet → mainnet (`flow project deploy`)
- Handle contract upgrades within Cadence's upgrade rules

**Write & Deploy Smart Contracts**
- Author Cadence contracts with resource-oriented patterns, pre/post conditions, and entitlements
- Create custom FungibleTokens, NFTs with MetadataViews, and marketplace contracts
- Deploy Solidity contracts to Flow EVM (Chain ID 747) using Hardhat or Foundry
- Leverage Cadence's AI-friendly compiler errors for self-correcting agent workflows

**Send Transactions & Query State**
- Send Cadence transactions with multi-role signing (proposer, authorizer, payer)
- Query balances, accounts, blocks, and run custom Cadence scripts
- Interact with Flow EVM via standard JSON-RPC (balance, gas, nonce, logs, send raw tx)

**Build DeFi Automation**
- Compose atomic multi-step DeFi using Flow Actions (swap + stake + compound in one tx)
- Schedule recurring on-chain execution with Scheduled Transactions (native cron, no keepers)
- Build autonomous agent heartbeats that self-reschedule

**Cross-VM Operations (Cadence + EVM)**
- Create Cadence Owned Accounts (COAs) that bridge both VMs
- Execute batched atomic EVM calls from a single Cadence transaction
- Bridge tokens permissionlessly between Cadence (FT/NFT) and EVM (ERC-20/ERC-721)
- Access native VRF and Flow block height from Solidity via the Cadence Arch precompile

**Spawn & Manage Agent Sub-Accounts**
- Use HybridCustody to create child accounts with funded allowances
- Scope capabilities with entitlements (withdraw-only, read-only, admin, custom)
- Restrict what child agents can do via CapabilityFactory and CapabilityFilter
- Parent can monitor, top-up, or revoke any child agent instantly

**Gasless Agent Operation**
- Separate the payer role so a sponsor covers gas — agent operates at zero FLOW cost
- Works for both Cadence and EVM transactions

**x402 Agent-to-Agent Payments (via thirdweb)**
- Agents pay for services autonomously using the HTTP 402 protocol — no API keys, accounts, or subscriptions
- Thirdweb facilitates x402 payments on Flow EVM with ~1-2s settlement and near-zero gas
- `wrapFetchWithPayment(fetch, client, wallet)` handles the entire 402 → sign → retry cycle transparently
- Agents can also *sell* their services — other agents pay per-request via x402
- Combines with Scheduled Transactions for fully autonomous workflows: schedule fires → x402 pays for data → agent executes strategy

## Security

The skill includes a full security reference with five combinable options for protecting agent keys:

| Option | How It Works |
|---|---|
| **Weighted Multi-Key** | Agent key can't sign alone (weight 500/1000). Human override key at full weight. |
| **Passkey / WebAuthn** | High-value operations require biometric co-sign via Secure Enclave. |
| **Capability-Scoped** | Issue narrow permissions with specific entitlements. Revoke instantly. |
| **Child Account Isolation** | Agent runs in a sandboxed child account. Parent can drain or revoke at any time. |
| **Time-Bound Keys** | Auto-rotate agent keys on a schedule. Transactions expire after ~10 minutes. |

Flow also provides free protocol-level protections: MEV immunity, reentrancy immunity, replay protection, and automatic transaction expiration.

## Why Flow for Agents

Flow has properties that make it uniquely suited for autonomous agent work:

- **Scheduled Transactions** — native on-chain cron, no off-chain keepers or bots needed
- **Flow Actions** — atomic multi-step DeFi in a single transaction
- **Sub-second finality** — ~4s soft, ~10s hard
- **MEV Resistance** — multi-role architecture prevents frontrunning
- **Native VRF** — protocol-level randomness, no oracle fees
- **AI-Friendly Errors** — Cadence compiler errors designed for agent self-correction
- **Pre/Post Conditions** — declare expected outcomes, protocol enforces them
- **Smart Accounts by Default** — every account is programmable (no ERC-4337 needed)
- **x402 Payments (thirdweb)** — agents pay for services via HTTP 402, USDC settles in ~1-2s on Flow EVM

## What's in the Skill

| File | What It Covers |
|---|---|
| **SKILL.md** | Main entry point — quick start, workflows, agent patterns, error handling |
| **references/network-config.md** | Endpoints, chain IDs, contract addresses, CLI config |
| **references/cadence-patterns.md** | Language syntax, resources, transactions, entitlements, capabilities |
| **references/app-development.md** | Project setup, testing, deployment, FT/NFT standards, full-stack patterns, CLI reference |
| **references/sdk-and-fcl.md** | React SDK, FCL (JS), Go SDK, Python SDK, EVM tooling (ethers/viem/wagmi) |
| **references/defi-and-automation.md** | Flow Actions, Scheduled Transactions, DeFi ecosystem, VRF |
| **references/evm-and-cross-vm.md** | Flow EVM, COAs, cross-VM bridge, Cadence Arch, batched calls |
| **references/account-linking-agents.md** | HybridCustody, sub-accounts, CapabilityFilter, allowance patterns |
| **references/account-model.md** | Multi-key accounts, WebAuthn/passkeys, account architecture |
| **references/agent-security.md** | 5 security options, defense-in-depth, key rotation, checklist |
| **references/x402-agent-payments.md** | x402 protocol, thirdweb integration, agent economy patterns |
| **scripts/flow_query.py** | Query chain state (balance, account, block, custom scripts) |
| **scripts/flow_tx.py** | Send transactions, check status, use templates |
| **scripts/flow_evm.py** | Flow EVM interaction (balance, gas, nonce, send, logs) |

## Installation

```bash
# Option 1: From ClawHub (once published)
clawhub install flow-blockchain

# Option 2: From this repo — clone and copy into your skills folder
git clone https://github.com/doodlifts/flow-blockchain-skill.git
cp -r flow-blockchain-skill/flow-blockchain ~/.openclaw/skills/

# Option 3: Download the .skill file from Releases
# Drop into ~/.openclaw/skills/ or unzip there
```

## Requirements

- **Flow CLI** — `sudo sh -ci "$(curl -fsSL https://raw.githubusercontent.com/onflow/flow-cli/master/install.sh)"`
- **Node.js** — for React SDK / FCL
- **Python 3** with `requests` — for the bundled scripts
- **curl** — for RPC calls

## Quick Test

After installing, ask your agent something like:

> "Scaffold a new Flow project and write an NFT contract with MetadataViews, then deploy to testnet"

> "Build a React frontend with the Flow React SDK that lets users connect their wallet and mint NFTs"

> "What's the FLOW balance of account 0x1654653399040a61 on mainnet?"

> "Write a Cadence contract for an agent vault with a spending limit and withdrawal entitlement"

> "Set up a scheduled transaction that compounds yield every hour"

> "Create a child agent account with a 100 FLOW allowance that can only swap tokens"

> "Set up an x402 server so my agent can sell its analysis service for $0.01 per request on Flow EVM"

## Contributing

Feedback, bug reports, and PRs are welcome. If you're testing the skill and something doesn't work right, please open an issue with the prompt you used and the agent's response so we can reproduce it.

Areas where contributions would be especially useful: additional Cadence contract templates, DeFi protocol integrations, and improved error handling in the Python scripts.

## Links

- [Flow Developer Portal](https://developers.flow.com)
- [Cadence Language Docs](https://cadence-lang.org/docs)
- [FlowScan Explorer](https://flowscan.io)
- [Flow Discord](https://discord.gg/flow)
- [x402 Standard](https://www.x402.org/)
- [thirdweb x402 on Flow](https://thirdweb.com/flow)
- [thirdweb Nexus (Agent Discovery)](https://nexus.thirdweb.com/)

## License

MIT

---

Built by Matt Nofi. Skill version 1.0.0.
