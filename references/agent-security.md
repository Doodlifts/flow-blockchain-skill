# Agent Key Security on Flow

## Table of Contents
- Defense-in-Depth Architecture
- Option 1: Weighted Multi-Key (Tiered Agent Permissions)
- Option 2: Passkey / WebAuthn Gate for High-Value Transactions
- Option 3: Capability-Scoped Agent (Least Privilege)
- Option 4: Child Account with Spending Caps
- Option 5: Time-Bound & Expiring Keys
- Combining Options (Recommended Configurations)
- Protocol-Level Protections (Free)
- Key Rotation & Compromise Recovery
- Security Checklist

## Defense-in-Depth Architecture

Flow offers six layers of protection for agent operations. Each layer is independent — compromise of one does not compromise others:

```
Layer 1 — Key Security
  Passkeys (Secure Enclave), multi-device keys, hardware wallets

Layer 2 — Transaction Authorization
  Weighted multi-sig, biometric approval gates, human override

Layer 3 — Capability Restrictions
  Entitlement-scoped capabilities, per-operation grants, instant revocation

Layer 4 — Smart Contract Enforcement
  Pre/post conditions (spending limits, whitelists, outcome verification)

Layer 5 — Network Properties (free, automatic)
  MEV immunity, reentrancy immunity, replay protection, tx expiration

Layer 6 — Custody Model
  Child account isolation, CapabilityFilter (default-deny), parent override
```

## Option 1: Weighted Multi-Key (Tiered Agent Permissions)

Flow accounts support multiple keys with configurable weights (0-1000). A transaction requires cumulative signature weight >= 1000.

### Configurations

**Agent + Human Override (Recommended Starting Point):**
```
Key 0: Agent key      — weight 500  (ECDSA_P256, SHA3_256)
Key 1: Human key      — weight 1000 (ECDSA_P256, SHA3_256)
```
- Agent CANNOT act alone (500 < 1000)
- Human CAN act alone (1000 >= 1000)
- Both together CAN act (1500 >= 1000)
- Human can rotate or revoke agent key unilaterally

**Agent Autonomous + Human Failsafe:**
```
Key 0: Agent key      — weight 1000 (agent operates independently)
Key 1: Human key      — weight 1000 (human can override/revoke)
```
- Agent operates fully autonomously
- Human retains full override capability
- Human can revoke agent key at any time

**Multi-Agent Consensus (2-of-3):**
```
Key 0: Agent A        — weight 500
Key 1: Agent B        — weight 500
Key 2: Human overseer — weight 1000
```
- Any 2 agents must agree (500 + 500 = 1000)
- OR human alone can act
- Prevents single agent compromise

### Implementation

```cadence
transaction(agentPublicKey: String) {
    prepare(signer: auth(Keys) &Account) {
        // Add agent key with restricted weight
        let key = PublicKey(
            publicKey: agentPublicKey.decodeHex(),
            signatureAlgorithm: SignatureAlgorithm.ECDSA_P256
        )
        signer.keys.add(
            publicKey: key,
            hashAlgorithm: HashAlgorithm.SHA3_256,
            weight: 500.0  // Cannot sign alone
        )
    }
}
```

## Option 2: Passkey / WebAuthn Gate for High-Value Transactions

Flow natively supports passkeys (FLIP 264) — private keys stored in device Secure Enclave, authenticated via biometrics.

### How It Protects Agents

```
Low-value operations:  Agent key signs autonomously
High-value operations: Require passkey co-signature (Face ID / Touch ID)
```

### Supported Algorithms
- **ES256** (P-256 / secp256r1) — Apple Secure Enclave, Android Keystore
- **ES256k** (secp256k1) — Ledger, traditional hardware wallets

### Configuration

```
Key 0: Agent software key — weight 500 (routine ops)
Key 1: Passkey (Secure Enclave) — weight 500 (co-sign for high value)
Key 2: Hardware wallet (Ledger) — weight 1000 (emergency override)
```

**Result:** Agent handles routine tasks autonomously. Transfers above threshold require user biometric approval on their device. Hardware wallet provides offline recovery.

### Why This Matters

- Private key NEVER leaves device hardware
- Cannot be exfiltrated by software exploits
- Cannot be phished (domain-bound)
- Cross-device sync available (iCloud, Google) for recovery
- Zero gas overhead for verification (native, not smart contract)

## Option 3: Capability-Scoped Agent (Least Privilege)

Instead of giving an agent full account access, issue narrow capabilities with specific entitlements.

### Pattern: Read-Only Agent

```cadence
// Agent can only READ balance — nothing else
let readCap = signer.capabilities.storage.issue<
    &{FungibleToken.Balance}  // No auth entitlements = read-only
>(/storage/flowTokenVault)
// Agent receives this capability — can check balance, cannot withdraw
```

### Pattern: Withdraw-Only Agent (Capped)

```cadence
// Agent can withdraw from a limited sub-vault
// Deploy a "budget vault" with pre/post conditions:
access(all) resource BudgetVault {
    access(all) var balance: UFix64
    access(all) let maxWithdraw: UFix64  // Per-tx limit
    access(all) let dailyLimit: UFix64   // Daily cumulative limit
    access(all) var spentToday: UFix64

    access(AgentWithdraw) fun withdraw(amount: UFix64): @FlowToken.Vault {
        pre {
            amount <= self.maxWithdraw: "Exceeds per-transaction limit"
            self.spentToday + amount <= self.dailyLimit: "Exceeds daily limit"
            self.balance >= amount: "Insufficient balance"
        }
        post {
            self.balance == before(self.balance) - amount
        }
        self.spentToday = self.spentToday + amount
        self.balance = self.balance - amount
        // ... return vault
    }
}

// Issue capability with ONLY AgentWithdraw entitlement
let agentCap = signer.capabilities.storage.issue<
    auth(AgentWithdraw) &BudgetVault
>(/storage/agentBudget)
```

### Pattern: Operation-Specific Capabilities

```cadence
entitlement Swap        // Can swap tokens
entitlement Stake       // Can stake tokens
entitlement Bridge      // Can bridge cross-VM
entitlement Admin       // Can change settings

// DeFi Agent gets: Swap + Stake
let defiCap = signer.capabilities.storage.issue<
    auth(Swap, Stake) &AgentController
>(/storage/agentController)

// Bridge Agent gets: Bridge only
let bridgeCap = signer.capabilities.storage.issue<
    auth(Bridge) &AgentController
>(/storage/agentController)
```

### Instant Revocation

```cadence
// Revoke ALL capabilities for a specific storage path
signer.capabilities.storage.getControllers(forPath: /storage/agentBudget)
    .forEach { controller in
        controller.delete()  // Immediately invalidates all issued capabilities
    }
// Agent can no longer borrow — access is cut off instantly
```

## Option 4: Child Account with Spending Caps

Use HybridCustody to isolate agent operations in a separate account with enforced limits.

### Architecture

```
Parent (User Wallet)
  └── Child (Agent Account)
       ├── CapabilityFilter: ONLY FungibleToken.Provider allowed
       ├── Funded with 100 FLOW (allowance)
       ├── Cannot access parent's assets
       └── Parent can revoke, drain, or destroy at any time
```

### Why Child Accounts Are Safer

| Risk | Protection |
|---|---|
| Agent overspends | Child only has funded allowance — cannot access parent vault |
| Agent compromised | Revoke child via `manager.removeChild()` — instant |
| Agent deploys malicious contract | CapabilityFilter prevents contract deployment entitlement |
| Agent accesses wrong assets | Filter allows only specific token types |
| Agent goes rogue | Parent drains child account balance |

### Emergency Shutdown

```cadence
// Parent can immediately revoke child access
transaction(childAddress: Address) {
    prepare(parent: auth(BorrowValue) &Account) {
        let manager = parent.storage.borrow<
            auth(HybridCustody.Manage) &HybridCustody.Manager
        >(from: HybridCustody.ManagerStoragePath)!

        // Option A: Remove child (revoke all capabilities)
        manager.removeChild(addr: childAddress)

        // Option B: Drain child's FLOW balance back to parent
        // (via borrowed capability before removing)
    }
}
```

## Option 5: Time-Bound & Expiring Keys

### Transaction Expiration

Flow transactions expire after ~10 minutes (600 blocks on mainnet). Agent-signed transactions cannot be replayed indefinitely.

### Key Rotation Schedule

```cadence
// Rotate agent key periodically (e.g., daily, weekly)
transaction(newAgentKey: String) {
    prepare(signer: auth(Keys) &Account) {
        // Revoke old agent key
        signer.keys.revoke(keyIndex: 0)

        // Add fresh key
        let key = PublicKey(
            publicKey: newAgentKey.decodeHex(),
            signatureAlgorithm: SignatureAlgorithm.ECDSA_P256
        )
        signer.keys.add(
            publicKey: key,
            hashAlgorithm: HashAlgorithm.SHA3_256,
            weight: 500.0
        )
    }
}
```

### Scheduled Key Rotation

Combine with Scheduled Transactions for automatic key rotation:

```
Scheduled handler runs weekly →
  Generates new key pair →
  Rotates agent key on-chain →
  Stores new private key in secure storage →
  Old key automatically invalidated
```

## Combining Options (Recommended Configurations)

### Low-Risk Agent (Monitor / Read-Only)

```
Setup: Read-only capabilities only (no auth entitlements)
Keys:  Single agent key, weight 1000
Extra: No child account needed — agent can't mutate state
```

### Medium-Risk Agent (DeFi Automation)

```
Setup: Child account + BudgetVault + CapabilityFilter
Keys:  Agent key (weight 500) + Passkey (weight 500)
Extra: Spending cap per-tx and daily, parent oversight
```

### High-Risk Agent (Full Autonomous Trading)

```
Setup: Child account + COA + HybridCustody + Scheduled heartbeat
Keys:  Agent key (weight 500) + Passkey (weight 500) + Ledger (weight 1000)
Extra: Pre/post conditions on ALL transactions, daily key rotation
```

## Protocol-Level Protections (Free)

These are always active on Flow — no configuration needed:

### MEV Immunity

Flow's multi-role architecture separates transaction selection from execution. Validators cannot frontrun, sandwich, or extract value from agent transactions.

**Impact:** Trading agents, liquidation bots, and arbitrage operate at predictable costs with no invisible fees.

### Reentrancy Immunity

Cadence's resource model prevents reentrancy by design. If a resource method is executing, no external code can obtain a second reference to that resource.

**Impact:** Agents calling untrusted contracts cannot trigger reentrancy exploits.

### Replay Protection

Every transaction includes a sequence number tied to the proposer key. Each number can only be used once.

**Impact:** Signed agent transactions cannot be replayed.

### Transaction Expiration

Transactions expire after ~600 blocks (~10 minutes). Old agent-signed payloads become invalid automatically.

## Key Rotation & Compromise Recovery

### If Agent Key Is Compromised

```
1. Human uses override key (weight 1000) to sign immediately:
2. → Revoke compromised agent key
3. → Generate and add new agent key
4. → If child account: drain funds back to parent
5. → If capabilities: revoke all controllers
6. → Review transaction history for unauthorized actions
```

### Social Recovery Pattern

```
Account with 5 recovery keys (weight 250 each):
  Key 0: Agent key (weight 500)
  Key 1: User device (weight 500)
  Key 2: Trusted friend A (weight 250)
  Key 3: Trusted friend B (weight 250)
  Key 4: Recovery service (weight 250)

Normal operation: Agent + User (1000)
Recovery: Any 4 of keys 1-4 (1000)
```

## Known Limitations

### CLI Multi-Sig Is Broken (as of v2.14.2)

The `flow transactions build` → `flow transactions sign` → `flow transactions send-signed` pipeline **does not work**. The `sign` command fails with:
```
failed to decode partial transaction from <RLP file>
```
It cannot read its own `build` output. Tested on both testnet and mainnet.

**Workaround:** Use single-key signing where the signer has sufficient weight alone (≥ 1000):
```bash
flow transactions send my_tx.cdc --signer mainnet-human --network mainnet
```

**For proper multi-key co-signing**, use FCL (Flow Client Library) in a browser or server environment — not the CLI. The agent proposes the transaction, and the human/passkey co-signs via FCL.

### Agent Key Cannot Transact Alone at Weight 500

If an agent key has weight 500, attempting to sign alone produces:
```
payer account does not have sufficient signatures (500 < 1000)
```
This is expected and correct. The human key at weight 1000 must sign, or both agent (500) + passkey (500) must co-sign via FCL.

### Private Key Storage

The CLI warns when keys are stored as inline hex in `flow.json`. Move them to `.pkey` files:
```bash
flow config extract-key --all
```
This creates separate `.pkey` files and updates `flow.json` to reference them. Add `*.pkey` to `.gitignore`.

## Security Checklist

Before deploying an agent on Flow:

- [ ] Agent key weight is < 1000 (cannot act alone on high-value ops)
- [ ] Human override key exists with weight >= 1000
- [ ] Agent operates in child account (isolated from main assets)
- [ ] CapabilityFilter restricts to necessary operations only
- [ ] Pre/post conditions enforce spending limits
- [ ] Passkey configured for high-value transaction co-signing
- [ ] Key rotation schedule defined (weekly minimum)
- [ ] Emergency shutdown procedure documented and tested
- [ ] Agent capabilities are revocable via controllers
- [ ] Private keys stored in Secure Enclave (not software)
- [ ] All agent transactions expire after 10 minutes
- [ ] Agent uses sponsored/gasless tx (no direct FLOW needed)
