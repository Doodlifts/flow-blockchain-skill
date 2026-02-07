# Flow DeFi, Actions & Automation

## Table of Contents
- Flow Actions (Composable DeFi Primitives)
- Scheduled Transactions (Onchain Cron)
- Agent Automation Patterns
- DeFi Ecosystem
- Cross-VM Bridge
- Native VRF (Onchain Randomness)

## Flow Actions — Composable DeFi Primitives

Flow Actions are protocol-native composable operations. Five core primitives:

| Primitive | Purpose | Example |
|---|---|---|
| **Source** | Provide tokens on demand | Vault withdrawal, reward claiming |
| **Sink** | Accept token deposits | Vault deposit, LP staking |
| **Swapper** | Exchange token types | DEX trade, cross-chain bridge |
| **Flasher** | Flash loan provisioning | Uncollateralized lending |
| **Price Oracle** | Price data | On-chain price feeds |

### Atomic Multi-Step Workflow

A single transaction can compose multiple Actions atomically:

```
Claim rewards → Swap FLOW→USDC → Add liquidity → Stake LP tokens
```

All steps succeed or all revert. No partial execution risk.

### Action Connectors

Connectors implement Action interfaces for specific protocols:

```cadence
// VaultSink — deposits tokens into a vault
import FungibleTokenConnectors from 0xCONNECTORS

// Create a sink that deposits into a vault
let sink = FungibleTokenConnectors.VaultSink(
    capability: vaultCap,
    maxBalance: 1000.0
)
sink.deposit(from: <-tokens)
```

### Building Custom Actions

```cadence
import FlowActions from 0xFLOWACTIONS

// Implement the Swapper interface
access(all) resource MySwapper: FlowActions.Swapper {
    access(all) fun swap(from: @{FungibleToken.Vault}): @{FungibleToken.Vault} {
        // Custom swap logic — call DEX, bridge, etc.
        let output <- dex.swap(input: <-from)
        return <-output
    }
}
```

## Scheduled Transactions — Onchain Cron

Scheduled Transactions run autonomously at future times without external triggers. This is Flow's killer feature for agents.

### How It Works

1. Define a **TransactionHandler** resource with `executeTransaction()` function
2. Save handler to account storage
3. Create a capability and schedule it via `FlowTransactionSchedulerUtils.Manager`
4. Network executes the handler at the scheduled time

### Basic Pattern

```cadence
import FlowTransactionScheduler from 0xSCHEDULER
import FlowTransactionSchedulerUtils from 0xSCHEDULERUTILS

// Step 1: Define handler resource
access(all) resource MyHandler: FlowTransactionScheduler.TransactionHandler {
    access(FlowTransactionScheduler.Execute) fun executeTransaction() {
        // This runs autonomously at scheduled time
        // Example: rebalance portfolio, compound yield, send payment
    }
}

// Step 2: Transaction to schedule
transaction(executeAfter: UFix64) {
    prepare(signer: auth(SaveValue, IssueStorageCapabilityController) &Account) {
        // Create and save handler
        let handler <- create MyHandler()
        signer.storage.save(<-handler, to: /storage/myHandler)

        // Issue capability
        let cap = signer.capabilities.storage.issue<
            auth(FlowTransactionScheduler.Execute) &{FlowTransactionScheduler.TransactionHandler}
        >(/storage/myHandler)

        // Schedule it
        FlowTransactionSchedulerUtils.Manager.schedule(
            handlerCapability: cap,
            executeAfter: executeAfter
        )
    }
}
```

### Agent Use Cases for Scheduled Transactions

| Use Case | Pattern |
|---|---|
| **Recurring payments** | Schedule monthly transfers, auto-pay subscriptions |
| **Yield compounding** | Auto-claim and restake rewards on interval |
| **Portfolio rebalancing** | Periodic check + swap to maintain target allocation |
| **Price-triggered orders** | Schedule check, execute swap if threshold met |
| **Agent heartbeat** | Periodic "wake up" to check for new instructions |
| **Automated arbitrage** | Schedule frequent price checks across DEXes |
| **Subscription billing** | Charge users on schedule from authorized vaults |

### Self-Rescheduling Pattern (Persistent Automation)

```cadence
access(all) resource RecurringHandler: FlowTransactionScheduler.TransactionHandler {
    access(all) let interval: UFix64  // seconds between executions

    access(FlowTransactionScheduler.Execute) fun executeTransaction() {
        // 1. Do the work
        self.doWork()

        // 2. Reschedule self for next interval
        // (implementation varies — schedule new capability)
    }

    access(self) fun doWork() {
        // Agent logic here
    }

    init(interval: UFix64) {
        self.interval = interval
    }
}
```

## Agent Automation Patterns

### Pattern 1: Agent Heartbeat

Agent schedules periodic wakeup to check for instructions:

```
Schedule every 60s → executeTransaction() checks instruction queue →
  If new task: execute it
  If no task: reschedule and sleep
```

### Pattern 2: Agent Hierarchy (Big Bro / Little Sis)

Parent agent delegates recurring tasks to child agents:

```
Parent Agent (proposer) → creates Child Agent account →
  stores TransactionHandler in child account →
  schedules periodic execution →
  child auto-executes monitoring/trading/sweeping
```

### Pattern 3: DeFi Auto-Pilot

```
User deposits into vault →
  Scheduled handler checks yield rates every hour →
  If better rate found: withdraw + swap + deposit →
  All atomic via Flow Actions composition
```

## DeFi Ecosystem

### Major Protocols

| Protocol | Type | Notes |
|---|---|---|
| **IncrementFi** | DEX, Lending, Staking | Composable DeFi platform |
| **KittyPunch** | DEX, StableSwap | Low-slippage stablecoin trading, $15M+ TVL |
| **Trado** | Trading | Deep liquidity pools |
| **Flow ALP** | Yield | Risk-adjusted yield for consumers |

### Stablecoins & Bridged Assets

| Asset | Type | Source |
|---|---|---|
| USDC | Stablecoin | Bridged (Circle) |
| USDT | Stablecoin | Bridged |
| USDF | Stablecoin | PYUSD-backed, native |
| WETH | Wrapped ETH | Bridged |
| wBTC | Wrapped BTC | Bridged |

### Bridges

Flow connects to other chains via bridges (e.g., Stargate, Celer). The **VM Bridge** connects Flow Cadence ↔ Flow EVM atomically.

## Cross-VM Bridge (Cadence ↔ EVM)

Move assets between Cadence and EVM environments atomically:

```cadence
// Bridge FT from Cadence to EVM
import FlowEVMBridge from 0xBRIDGE

transaction(amount: UFix64, evmAddress: String) {
    prepare(signer: auth(BorrowValue) &Account) {
        let vault <- signer.storage.load<@FlowToken.Vault>(from: /storage/flowTokenVault)!
        let tokens <- vault.withdraw(amount: amount)
        FlowEVMBridge.bridgeToEVM(tokens: <-tokens, to: evmAddress)
        signer.storage.save(<-vault, to: /storage/flowTokenVault)
    }
}
```

Bridge supports: FT ↔ ERC-20, NFT ↔ ERC-721. Bridging is instant and atomic within one transaction.

## Native VRF (Onchain Randomness)

Flow provides protocol-level randomness — no oracle fees, no external dependencies.

### In Cadence

```cadence
// Simple random number (0 to max-1)
let random = revertibleRandom<UInt64>(modulo: 100)  // 0-99

// In a commit-reveal pattern for untrusted callers:
// Phase 1 (commit): User commits to accept result
// Phase 2 (reveal): Contract generates random + executes
```

### In Solidity (Flow EVM)

```solidity
// Access via Cadence Arch precompile at 0x0000000000000000000000010000000000000001
interface CadenceArch {
    function flowBlockHeight() external view returns (uint64);
    function getRandomSource(uint64 height) external view returns (bytes32);
}

// Call from your Solidity contract on Flow EVM
bytes32 randomSeed = CadenceArch(0x0000000000000000000000010000000000000001)
    .getRandomSource(block.number - 1);
```

### Security: Commit-Reveal Pattern

For contracts where callers could game randomness by reverting unfavorable results:

```cadence
// Commit phase: user commits (pays, makes choice)
// Reveal phase: separate tx generates random, applies result
// User cannot revert reveal since commit already happened
```
