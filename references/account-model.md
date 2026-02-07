# Flow Account Model & Security

## Table of Contents
- Account Architecture
- Multi-Key Accounts
- Hybrid Custody & Account Linking
- Walletless Onboarding
- WebAuthn / Passkeys
- Agent Account Patterns

## Account Architecture

Flow accounts differ fundamentally from Ethereum:

| Feature | Flow | Ethereum |
|---|---|---|
| Address source | Assigned by protocol | Derived from key |
| Keys per account | Multiple (weighted) | One |
| Smart accounts | All accounts natively | Requires ERC-4337 |
| Storage | On-account, FLOW-proportional | Global state trie |
| Account creation | Requires transaction + fee | Free (key derivation) |

### Account Structure

```
Account {
  address: Address           // Protocol-assigned
  balance: UFix64            // FLOW token balance
  keys: [AccountKey]         // Multiple weighted keys
  contracts: {String: Code}  // Deployed contracts
  storage: {Path: AnyResource}  // Resource storage
  capabilities: {Path: Capability}  // Published capabilities
}
```

### Storage Domains

```
/storage/    — Private, only account owner
/public/     — Public, anyone can borrow capabilities
/private/    — Deprecated in Cadence 1.0 (use entitlements)
```

Storage capacity scales with FLOW balance. Minimum 0.001 FLOW = ~100KB permanent storage.

## Multi-Key Accounts

Each account can have multiple keys with individual weights:

```cadence
// AccountKey structure
AccountKey {
  keyIndex: Int
  publicKey: PublicKey
  hashAlgorithm: HashAlgorithm  // SHA2_256, SHA3_256
  weight: UFix64                 // 0-1000
  isRevoked: Bool
}
```

A transaction is authorized when signing keys sum to weight >= 1000.

### Multi-Sig Pattern

```cadence
// Account with 3 keys, each weight 500
// Any 2 of 3 must sign (2 × 500 = 1000 ≥ 1000)
transaction {
    prepare(signer: auth(Keys) &Account) {
        signer.keys.add(
            publicKey: key1,
            hashAlgorithm: HashAlgorithm.SHA3_256,
            weight: 500.0
        )
        signer.keys.add(publicKey: key2, hashAlgorithm: .SHA3_256, weight: 500.0)
        signer.keys.add(publicKey: key3, hashAlgorithm: .SHA3_256, weight: 500.0)
    }
}
```

### Key Rotation

```cadence
transaction {
    prepare(signer: auth(Keys) &Account) {
        // Revoke old key
        signer.keys.revoke(keyIndex: 0)
        // Add new key
        signer.keys.add(publicKey: newKey, hashAlgorithm: .SHA3_256, weight: 1000.0)
    }
}
```

## Hybrid Custody & Account Linking

Flow's account linking enables delegated control without transferring ownership:

```
Parent Account ──controls──▶ Child Account
  (user wallet)               (app-created)
```

### How It Works

1. App creates **child account** for user (walletless onboarding)
2. User later links their **parent account** (real wallet)
3. Parent can access child's assets directly
4. Child can revoke parent access anytime

### Account Linking Code

```cadence
import HybridCustody from 0xHYBRIDCUSTODY

// Child account grants access to parent
transaction(parentAddress: Address) {
    prepare(child: auth(Storage, Capabilities) &Account) {
        let owned <- HybridCustody.createOwnedAccount(acct: child)
        // Grant parent access via published capability
        owned.publishToParent(
            parentAddress: parentAddress,
            factory: ...,
            filter: ...
        )
        child.storage.save(<-owned, to: HybridCustody.OwnedAccountStoragePath)
    }
}
```

### Agent Implications

- Agent can be a "child account" with app managing its keys
- Parent (user) can monitor/control agent's assets
- Agent operates autonomously but parent has oversight
- Revocable: user can unlink agent access anytime

## Walletless Onboarding

Flow enables user onboarding without requiring a wallet:

1. App creates custodial account for user
2. User interacts with app normally (no crypto knowledge needed)
3. Later, user can link a self-custody wallet (hybrid custody)
4. Assets seamlessly accessible from both app and wallet

This is critical for consumer DeFi: users start with zero crypto knowledge.

## WebAuthn / Passkeys

Flow natively supports passkey-based transaction signing (FLIP 264):

- Sign with Face ID, Touch ID, Windows Hello
- No seed phrases needed
- Keys stored in device secure enclave
- Cross-device sync via cloud (iCloud, Google)

### Supported Algorithms
- ES256 (P-256 / secp256r1)
- ES256k (secp256k1)

### Agent Implication
Passkeys enable secure human-in-the-loop approval for high-value agent transactions without seed phrase exposure.

## Creating Accounts on Mainnet vs Testnet

### Testnet (Free via Faucet)

```bash
# Generate key pair
flow keys generate --sig-algo ECDSA_P256

# Create account using faucet (free)
flow accounts create --key <PUBLIC_KEY> --network testnet
```

### Mainnet (Requires Existing Funded Account)

On mainnet, account creation is a real transaction that costs gas. You need an existing funded account to sponsor the creation.

```bash
# Step 1: Generate key pair (NEVER reuse testnet keys on mainnet)
flow keys generate --sig-algo ECDSA_P256

# Step 2: Create account — signer pays gas
flow accounts create \
  --key <PUBLIC_KEY> \
  --signer <EXISTING_FUNDED_ACCOUNT> \
  --network mainnet

# Step 3: Save to flow.json with .pkey file (not inline hex)
```

**flow.json account entry (mainnet):**
```json
{
  "mainnet-account": {
    "address": "YOUR_NEW_ADDRESS",
    "key": {
      "type": "file",
      "location": "mainnet-account.pkey"
    }
  }
}
```

**Costs:**
- Account creation: < 0.001 FLOW
- Each `add_key` transaction: ~0.00046 FLOW
- Use `flow config extract-key --all` to move inline hex keys to `.pkey` files

**Key safety rule:** Generate fresh keys per network. Do NOT reuse testnet keys on mainnet. Passkeys (P-256 Secure Enclave keys) are safe to reuse across networks — the private key never leaves the device regardless of which network references them.

### Adding Agent Keys (Multi-Key Setup)

```cadence
transaction(agentPublicKey: String) {
    prepare(signer: auth(Keys) &Account) {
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

```bash
flow transactions send add_agent_key.cdc <PUBLIC_KEY_HEX> \
  --signer mainnet-human \
  --network mainnet
```

### Sequence Number Behavior

When a transaction is rejected at the verification stage (e.g., insufficient key weight), the proposer key's sequence number does NOT increment. Only successful transactions increment the sequence number for the proposer key.

## Agent Account Patterns

### Pattern 1: Dedicated Agent Account

```
Agent gets own Flow account →
  Single key (weight 1000) held by agent runtime →
  Agent signs all transactions autonomously →
  Fund with FLOW for gas (or use sponsored tx)
```

Best for: Fully autonomous agents with limited budgets.

### Pattern 2: Multi-Key Agent + Human Override

```
Agent account with 2 keys:
  Key 0: Agent key (weight 500)
  Key 1: Human key (weight 1000)

Agent can sign routine tx alone (if weight threshold lowered)
Human can override/revoke anytime with full-weight key
```

Best for: Semi-autonomous agents where human retains control.

### Pattern 3: Hybrid Custody Agent

```
User's parent account ──links──▶ Agent child account
  User has full visibility + override
  Agent operates independently
  Revocable at any time
```

Best for: Consumer apps where agents manage DeFi on behalf of users.

### Pattern 4: Gasless Agent (Sponsored)

```
Agent account has no FLOW balance →
  Sponsor service pays gas via payer role →
  Agent only needs authorizer key →
  Zero cost to operate
```

Best for: High-frequency micro-operations, onboarding new agents.
