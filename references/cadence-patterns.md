# Cadence Smart Contract Patterns

## Table of Contents
- Language Basics
- Resource Model
- Contract Structure
- Transaction Structure
- Script Structure
- Access Control
- Events
- Pre/Post Conditions
- Fungible Token Pattern
- NFT Pattern
- Account Storage & Capabilities
- Error Handling

## Language Basics

Cadence is resource-oriented, inspired by Swift/Rust. Key differences from Solidity:
- Resources (`@`) enforce single-ownership — cannot be copied or lost
- Move operator (`<-`) transfers resource ownership
- Transactions are full Cadence code, not just function calls
- Native account abstraction — all accounts are smart accounts
- 128-bit fixed-point math (`Fix128`, `UFix128`) for DeFi precision

**Type system:**
- Integers: `Int`, `Int8`–`Int256`, `UInt`, `UInt8`–`UInt256`
- Fixed-point: `Fix64`, `UFix64` (8 decimals), `Fix128`, `UFix128` (24 decimals)
- Optionals: `T?` — must be explicitly unwrapped
- Arrays: `[T]`, Dictionaries: `{K: V}`
- Resources: `@T` — linear types

## Resource Model

```cadence
// Resources enforce ownership — they CANNOT be copied, only moved
access(all) resource Vault {
    access(all) var balance: UFix64

    init(balance: UFix64) {
        self.balance = balance
    }

    access(all) fun withdraw(amount: UFix64): @Vault {
        pre { self.balance >= amount: "Insufficient balance" }
        self.balance = self.balance - amount
        return <-create Vault(balance: amount)
    }

    access(all) fun deposit(from: @Vault) {
        self.balance = self.balance + from.balance
        destroy from
    }
}

// Moving resources (not copying)
let vault1 <- create Vault(balance: 100.0)
let vault2 <- vault1  // vault1 is now INVALID — ownership moved
```

## Contract Structure

```cadence
access(all) contract MyContract {

    // State variables
    access(all) var totalSupply: UFix64

    // Events
    access(all) event TokensMinted(amount: UFix64, to: Address)

    // Resources
    access(all) resource Vault {
        access(all) var balance: UFix64
        init(balance: UFix64) { self.balance = balance }
    }

    // Resource interfaces (define capabilities)
    access(all) resource interface Receiver {
        access(all) fun deposit(from: @Vault)
    }

    // Public functions
    access(all) fun getTotalSupply(): UFix64 {
        return self.totalSupply
    }

    // Contract initializer (runs once on deploy)
    init() {
        self.totalSupply = 0.0
    }
}
```

## Transaction Structure

Transactions have 4 phases and support multiple signers:

**Note:** Import addresses differ between mainnet, testnet, and emulator. Use `flow.json` aliases (see [network-config.md](network-config.md)) so the same Cadence file works across all networks.

```cadence
import FungibleToken from "FungibleToken"  // Resolved via flow.json aliases
import FlowToken from "FlowToken"

transaction(amount: UFix64, recipient: Address) {

    let sentVault: @{FungibleToken.Vault}

    // Phase 1: Access authorized accounts
    prepare(signer: auth(BorrowValue) &Account) {
        let vaultRef = signer.storage.borrow<auth(FungibleToken.Withdraw) &FlowToken.Vault>(
            from: /storage/flowTokenVault
        ) ?? panic("Could not borrow vault")
        self.sentVault <- vaultRef.withdraw(amount: amount)
    }

    // Phase 2: Pre-conditions (optional)
    pre {
        amount > 0.0: "Amount must be positive"
    }

    // Phase 3: Execute
    execute {
        let receiverRef = getAccount(recipient)
            .capabilities.borrow<&{FungibleToken.Receiver}>(/public/flowTokenReceiver)
            ?? panic("Could not borrow receiver")
        receiverRef.deposit(from: <-self.sentVault)
    }

    // Phase 4: Post-conditions (optional)
    post {
        // Verify expected outcomes
    }
}
```

### Signing Roles

Flow transactions have 3 distinct signing roles:

| Role | Purpose | Signs |
|---|---|---|
| **Proposer** | Initiates tx, provides sequence number | Payload |
| **Authorizer** | Accounts whose state may be mutated | Payload |
| **Payer** | Pays gas fees (can be different account!) | Envelope |

This enables **gasless transactions**: user authorizes, sponsor pays.

## Script Structure (Read-Only)

```cadence
import FungibleToken from 0xFUNGIBLETOKEN
import FlowToken from 0xFLOWTOKEN

access(all) fun main(address: Address): UFix64 {
    let account = getAccount(address)
    let vaultRef = account.capabilities.borrow<&{FungibleToken.Balance}>(
        /public/flowTokenBalance
    ) ?? panic("Could not borrow balance")
    return vaultRef.balance
}
```

Scripts can read ANY public data on ANY contract — no need for the contract author to anticipate the query.

## Access Control

```cadence
access(all)       // Public — anyone can call
access(self)      // Private — only within same type
access(contract)  // Only within same contract
access(account)   // All contracts in same account

// Entitlements (fine-grained capabilities)
entitlement Withdraw
entitlement Deposit

access(all) resource Vault {
    access(Withdraw) fun withdraw(amount: UFix64): @Vault { ... }
    access(Deposit) fun deposit(from: @Vault) { ... }
}
```

## Events

```cadence
// Declare in contract
access(all) event Transfer(amount: UFix64, from: Address, to: Address)
access(all) event NFTMinted(id: UInt64, metadata: {String: String})

// Emit in transaction/function
emit Transfer(amount: 100.0, from: 0x01, to: 0x02)
```

## Pre/Post Conditions — Transaction Safety

Pre/post conditions make complex transactions safe for AI agents:

```cadence
transaction(amount: UFix64) {
    prepare(signer: auth(BorrowValue) &Account) { ... }

    pre {
        amount <= 1000.0: "Transfer limit exceeded"
        amount > 0.0: "Must be positive"
    }

    execute { ... }

    post {
        // Verify outcomes — cannot mutate state here
        result.balance >= 0.0: "Balance cannot go negative"
    }
}
```

This is critical for agent safety: pre/post conditions guarantee transaction boundaries regardless of execution complexity.

## Fungible Token Pattern

```cadence
import FungibleToken from 0xFUNGIBLETOKEN

access(all) contract MyToken: FungibleToken {
    access(all) var totalSupply: UFix64

    access(all) resource Vault: FungibleToken.Vault {
        access(all) var balance: UFix64

        init(balance: UFix64) { self.balance = balance }

        access(FungibleToken.Withdraw) fun withdraw(amount: UFix64): @{FungibleToken.Vault} {
            self.balance = self.balance - amount
            return <-create Vault(balance: amount)
        }

        access(all) fun deposit(from: @{FungibleToken.Vault}) {
            let vault <- from as! @Vault
            self.balance = self.balance + vault.balance
            vault.balance = 0.0
            destroy vault
        }
    }

    access(all) fun createEmptyVault(): @Vault {
        return <-create Vault(balance: 0.0)
    }

    init() {
        self.totalSupply = 1_000_000.0
        let vault <- create Vault(balance: self.totalSupply)
        self.account.storage.save(<-vault, to: /storage/myTokenVault)
    }
}
```

## NFT Pattern

```cadence
import NonFungibleToken from 0xNONFUNGIBLETOKEN

access(all) contract MyNFT: NonFungibleToken {
    access(all) var totalSupply: UInt64

    access(all) resource NFT: NonFungibleToken.NFT {
        access(all) let id: UInt64
        access(all) let metadata: {String: String}

        init(metadata: {String: String}) {
            self.id = MyNFT.totalSupply
            self.metadata = metadata
            MyNFT.totalSupply = MyNFT.totalSupply + 1
        }
    }

    access(all) resource Collection: NonFungibleToken.Collection {
        access(all) var ownedNFTs: @{UInt64: {NonFungibleToken.NFT}}

        access(all) fun deposit(token: @{NonFungibleToken.NFT}) {
            let nft <- token
            self.ownedNFTs[nft.id] <-! nft
        }

        access(NonFungibleToken.Withdraw) fun withdraw(withdrawID: UInt64): @{NonFungibleToken.NFT} {
            return <- self.ownedNFTs.remove(key: withdrawID)!
        }

        init() { self.ownedNFTs <- {} }
    }

    access(all) fun createEmptyCollection(): @Collection {
        return <- create Collection()
    }

    init() { self.totalSupply = 0 }
}
```

## Account Storage & Capabilities

```cadence
// Save to storage
signer.storage.save(<-vault, to: /storage/myVault)

// Load from storage (moves out)
let vault <- signer.storage.load<@Vault>(from: /storage/myVault)

// Borrow reference (no move)
let vaultRef = signer.storage.borrow<&Vault>(from: /storage/myVault)

// Create public capability with entitlements
let cap = signer.capabilities.storage.issue<
    auth(FungibleToken.Withdraw) &{FungibleToken.Provider, FungibleToken.Receiver}
>(/storage/myVault)
signer.capabilities.publish(cap, at: /public/myVaultProvider)

// Issue read-only capability (no entitlements = read only)
let readCap = signer.capabilities.storage.issue<&{FungibleToken.Balance}>(/storage/myVault)
signer.capabilities.publish(readCap, at: /public/myVaultBalance)

// Borrow from public capability
let receiverRef = getAccount(address)
    .capabilities.borrow<&{FungibleToken.Receiver}>(/public/myVaultProvider)

// Check capability exists before publishing (avoid panic)
if signer.capabilities.get<&{FungibleToken.Balance}>(/public/myVaultBalance) == nil {
    let cap = signer.capabilities.storage.issue<&{FungibleToken.Balance}>(/storage/myVault)
    signer.capabilities.publish(cap, at: /public/myVaultBalance)
}
```

### Capability Controllers (Revocation)

```cadence
// Every issue() creates a controller the issuer retains
// Later, revoke access:
signer.capabilities.storage.getControllers(forPath: /storage/myVault)
    .forEach { controller in
        controller.delete()  // Revokes the capability — holder can no longer borrow
    }
```

### Entitlements on Account Access

```cadence
// Fine-grained account entitlements in transaction prepare blocks
prepare(signer: auth(BorrowValue) &Account) { ... }           // Read only
prepare(signer: auth(SaveValue, LoadValue) &Account) { ... }  // Read + write storage
prepare(signer: auth(AddKey, RevokeKey) &Account) { ... }     // Key management
prepare(signer: auth(AddContract) &Account) { ... }           // Deploy contracts
prepare(signer: auth(IssueStorageCapabilityController, PublishCapability) &Account) { ... }  // Capabilities
prepare(signer: auth(Storage, Keys, Contracts, Capabilities) &Account) { ... }  // Everything
```

### Custom Entitlements

```cadence
// Define custom entitlements for your contracts
entitlement Withdraw
entitlement Admin
entitlement Execute

access(all) resource AgentVault {
    access(all) var balance: UFix64

    // Only holders with Withdraw entitlement can call this
    access(Withdraw) fun withdraw(amount: UFix64): @FlowToken.Vault { ... }

    // Only Admin can change settings
    access(Admin) fun setLimit(limit: UFix64) { ... }

    // Anyone can read balance
    access(all) fun getBalance(): UFix64 { return self.balance }

    init() { self.balance = 0.0 }
}

// Issue capability with SPECIFIC entitlements
let withdrawCap = signer.capabilities.storage.issue<
    auth(Withdraw) &AgentVault
>(/storage/agentVault)
// Holder can withdraw but NOT call setLimit()

let adminCap = signer.capabilities.storage.issue<
    auth(Withdraw, Admin) &AgentVault
>(/storage/agentVault)
// Holder has full access
```

### Entitlement Mappings

```cadence
// Map outer access to inner access automatically
entitlement mapping VaultMapping {
    Withdraw -> FungibleToken.Withdraw
    Admin -> FungibleToken.Withdraw
}

access(all) resource Controller {
    access(mapping VaultMapping) fun getVault(): auth(mapping VaultMapping) &Vault {
        return self.vaultRef
    }
}
// If caller has Withdraw → gets auth(FungibleToken.Withdraw) &Vault
// If caller has Admin → also gets auth(FungibleToken.Withdraw) &Vault
```

For account linking patterns using capabilities and entitlements, see [references/account-linking-agents.md](account-linking-agents.md).

## Error Handling

```cadence
// Panic — immediate abort
panic("Something went wrong")

// Optional binding
let ref = account.storage.borrow<&Vault>(from: /storage/vault)
    ?? panic("Vault not found")

// Force-unwrap (panics on nil)
let balance = optionalBalance!

// Nil-coalescing
let balance = optionalBalance ?? 0.0
```
