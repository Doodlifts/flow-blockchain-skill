# Account Linking & Agent Sub-Accounts

## Table of Contents
- HybridCustody Architecture
- Entitlements Deep-Dive
- Capabilities & Capability Controllers
- Account Linking Code Patterns
- Agent Sub-Account with Allowance Pattern
- Agent Spawning Child Accounts
- CapabilityFactory & CapabilityFilter
- Async Linking via Inbox
- Contract Addresses

## HybridCustody Architecture

HybridCustody is Flow's native system for delegated account control — purpose-built for the agent pattern of spawning sub-accounts with constrained permissions.

### Core Resources

| Resource | Owner | Purpose |
|---|---|---|
| **Manager** | Parent account | Stores capabilities to all linked child accounts |
| **OwnedAccount** | Child account | Unrestricted account access, can create ChildAccount resources |
| **ChildAccount** | Child account | Restricted access, enforced by CapabilityFilter + CapabilityFactory |

### Access Hierarchy

```
Parent Account (Agent Controller)
  └── Manager resource (at /storage/HybridCustody/Manager)
       ├── ChildAccount cap → Sub-Agent A (restricted: can withdraw tokens, limited scope)
       ├── ChildAccount cap → Sub-Agent B (restricted: NFT operations only)
       └── OwnedAccount cap → Sub-Agent C (unrestricted: full control)
```

### Key Entitlements

```cadence
// HybridCustody entitlements
entitlement HybridCustody.Owner   // borrowAccount(), borrowCapabilityDelegator()
entitlement HybridCustody.Manage  // Manage linked accounts
entitlement HybridCustody.Child   // Child account access controls
```

## Entitlements Deep-Dive

Entitlements are Flow's fine-grained permission system. They declare what a reference/capability holder can do.

### Syntax

```cadence
// Declaring entitlements
entitlement Withdraw
entitlement Deposit
entitlement Admin

// Using entitlements on fields/functions
access(all) resource Vault {
    access(Withdraw) fun withdraw(amount: UFix64): @Vault { ... }
    access(Deposit) fun deposit(from: @Vault) { ... }
    access(Admin) fun setFeeRate(rate: UFix64) { ... }
    access(all) fun getBalance(): UFix64 { ... }  // Anyone can read
}
```

### Authorized References

```cadence
// A reference with specific entitlements
let ref: auth(Withdraw) &Vault  // Can call withdraw(), getBalance()
                                 // Cannot call deposit() or setFeeRate()

let adminRef: auth(Withdraw, Deposit, Admin) &Vault  // Can call everything

// In transaction prepare block
prepare(signer: auth(BorrowValue, SaveValue) &Account) {
    // signer can borrow and save — but not load, add keys, etc.
}
```

### Account Entitlements (Fine-Grained)

**Storage:**
| Entitlement | Grants |
|---|---|
| `SaveValue` | `account.storage.save()` |
| `LoadValue` | `account.storage.load()` |
| `BorrowValue` | `account.storage.borrow()` |
| `CopyValue` | `account.storage.copy()` |
| `Storage` | All of the above |

**Keys:**
| Entitlement | Grants |
|---|---|
| `AddKey` | `account.keys.add()` |
| `RevokeKey` | `account.keys.revoke()` |
| `Keys` | Both |

**Capabilities:**
| Entitlement | Grants |
|---|---|
| `IssueStorageCapabilityController` | Issue storage capabilities |
| `PublishCapability` | Publish capabilities to public paths |
| `UnpublishCapability` | Remove published capabilities |
| `Capabilities` | All capability operations |

**Contracts:**
| Entitlement | Grants |
|---|---|
| `AddContract` | Deploy contracts |
| `UpdateContract` | Update existing contracts |
| `RemoveContract` | Remove contracts |
| `Contracts` | All contract operations |

### Entitlement Mappings

Map outer entitlements to inner ones — when a parent has access to a resource, define what nested access they receive:

```cadence
entitlement mapping AccountMapping {
    // If you have Owner, you get Withdraw on nested resources
    HybridCustody.Owner -> FungibleToken.Withdraw
    HybridCustody.Owner -> NonFungibleToken.Withdraw

    // If you have Manage, you only get read access
    HybridCustody.Manage -> FungibleToken.Balance
}

access(all) resource AgentController {
    access(mapping AccountMapping) fun getVaultRef(): auth(mapping AccountMapping) &Vault {
        // Returned ref entitlements depend on caller's entitlements
    }
}
```

## Capabilities & Capability Controllers

### Creating and Publishing Capabilities

```cadence
prepare(signer: auth(IssueStorageCapabilityController, PublishCapability) &Account) {

    // Step 1: Issue a capability from storage
    let cap = signer.capabilities.storage.issue<
        auth(FungibleToken.Withdraw) &{FungibleToken.Provider, FungibleToken.Balance}
    >(/storage/flowTokenVault)

    // Step 2: Publish for external access
    signer.capabilities.publish(cap, at: /public/flowTokenProvider)

    // Step 3: Others can borrow
    // let ref = getAccount(address).capabilities.borrow<&{FungibleToken.Balance}>(/public/flowTokenProvider)
}
```

### Capability Controllers (Revocation)

Every issued capability creates a **controller** that the issuer retains:

```cadence
prepare(signer: auth(IssueStorageCapabilityController) &Account) {
    // Issue — returns both capability AND controller
    let cap = signer.capabilities.storage.issue<&MyResource>(/storage/myResource)

    // Controller is automatically tracked
    // Later, to revoke:
    signer.capabilities.storage.getControllers(forPath: /storage/myResource)
        .forEach { controller in
            controller.delete()  // Revokes the capability
        }
}
```

### Checking Before Publishing

```cadence
// Avoid double-publish panic
if signer.capabilities.get<&{FungibleToken.Balance}>(/public/flowTokenBalance) == nil {
    let cap = signer.capabilities.storage.issue<&{FungibleToken.Balance}>(/storage/flowTokenVault)
    signer.capabilities.publish(cap, at: /public/flowTokenBalance)
}
```

## Account Linking Code Patterns

### Create and Link Child Account (Synchronous)

```cadence
#allowAccountLinking

import HybridCustody from 0xHYBRIDCUSTODY
import CapabilityFilter from 0xCAPABILITYFILTER
import CapabilityFactory from 0xCAPABILITYFACTORY

transaction(parentAddress: Address) {
    prepare(child: auth(Storage, Capabilities, Keys) &Account) {

        // 1. Create OwnedAccount resource (wraps child's full account capability)
        let ownedAcct <- HybridCustody.createOwnedAccount(acct: child)

        // 2. Get references to filter and factory
        let filter = getAccount(0xFILTER_ADDRESS)
            .capabilities.borrow<&{CapabilityFilter.Filter}>(/public/CapabilityFilter)
            ?? panic("No filter")

        let factory = getAccount(0xFACTORY_ADDRESS)
            .capabilities.borrow<&CapabilityFactory.Manager>(/public/CapabilityFactory)
            ?? panic("No factory")

        // 3. Publish to parent — creates ChildAccount with filter/factory constraints
        ownedAcct.publishToParent(
            parentAddress: parentAddress,
            factory: factory,
            filter: filter
        )

        // 4. Save OwnedAccount to child's storage
        child.storage.save(<-ownedAcct, to: HybridCustody.OwnedAccountStoragePath)
    }
}
```

### Parent Claims Linked Account

```cadence
import HybridCustody from 0xHYBRIDCUSTODY

transaction(childAddress: Address) {
    prepare(parent: auth(Storage, Capabilities) &Account) {

        // 1. Get or create Manager
        if parent.storage.borrow<&HybridCustody.Manager>(from: HybridCustody.ManagerStoragePath) == nil {
            let manager <- HybridCustody.createManager()
            parent.storage.save(<-manager, to: HybridCustody.ManagerStoragePath)
        }

        let manager = parent.storage.borrow<
            auth(HybridCustody.Manage) &HybridCustody.Manager
        >(from: HybridCustody.ManagerStoragePath)!

        // 2. Add child account
        manager.addAccount(childAddress: childAddress)
    }
}
```

### Parent Accesses Child's Resources

```cadence
import HybridCustody from 0xHYBRIDCUSTODY
import FungibleToken from 0xFUNGIBLETOKEN

transaction(childAddress: Address, amount: UFix64) {
    prepare(parent: auth(BorrowValue) &Account) {

        let manager = parent.storage.borrow<
            auth(HybridCustody.Manage) &HybridCustody.Manager
        >(from: HybridCustody.ManagerStoragePath)!

        // Borrow child account reference
        let childAcct = manager.borrowAccount(addr: childAddress)
            ?? panic("No linked child account")

        // Get capability to child's vault (subject to CapabilityFilter)
        let vaultCap = childAcct.getCapability(
            controllerID: vaultControllerID,
            type: Type<auth(FungibleToken.Withdraw) &{FungibleToken.Provider}>()
        ) ?? panic("Capability not available")

        let vaultRef = vaultCap.borrow<auth(FungibleToken.Withdraw) &{FungibleToken.Provider}>()!

        // Withdraw from child — parent exercises delegated authority
        let tokens <- vaultRef.withdraw(amount: amount)
        // ... deposit elsewhere
    }
}
```

## Agent Sub-Account with Allowance Pattern

This is the killer pattern for agent hierarchies: parent agent spawns child agents with constrained budgets and permissions.

### Architecture

```
Controller Agent (Parent)
  ├── DeFi Agent (Child) — can: withdraw up to 100 FLOW, swap tokens
  ├── Monitor Agent (Child) — can: read all state, emit alerts (no withdrawals)
  └── NFT Agent (Child) — can: mint/transfer NFTs (no token access)
```

### Step 1: Parent Creates Child Account

```cadence
import FlowToken from 0xFLOWTOKEN
import FungibleToken from 0xFUNGIBLETOKEN

transaction(childPublicKey: String, initialFunding: UFix64) {
    prepare(parent: auth(BorrowValue) &Account) {

        // Create new account (parent pays creation fee)
        let child = Account(payer: parent)

        // Add child's key
        let key = PublicKey(
            publicKey: childPublicKey.decodeHex(),
            signatureAlgorithm: SignatureAlgorithm.ECDSA_P256
        )
        child.keys.add(
            publicKey: key,
            hashAlgorithm: HashAlgorithm.SHA3_256,
            weight: 1000.0
        )

        // Fund child with initial allowance
        let parentVault = parent.storage.borrow<
            auth(FungibleToken.Withdraw) &FlowToken.Vault
        >(from: /storage/flowTokenVault)!

        let funding <- parentVault.withdraw(amount: initialFunding)

        let childVault = child.storage.borrow<&{FungibleToken.Receiver}>(
            from: /storage/flowTokenVault
        ) ?? panic("Child vault not found")

        childVault.deposit(from: <-funding)
    }
}
```

### Step 2: Link Child to Parent with Restricted Capabilities

```cadence
#allowAccountLinking

import HybridCustody from 0xHYBRIDCUSTODY
import CapabilityFilter from 0xCAPABILITYFILTER

transaction(parentAddress: Address) {
    prepare(child: auth(Storage, Capabilities) &Account) {

        let ownedAcct <- HybridCustody.createOwnedAccount(acct: child)

        // Use a RESTRICTED filter — only allow specific capability types
        let filter = getAccount(0xFILTER_ADDRESS)
            .capabilities.borrow<&{CapabilityFilter.Filter}>(/public/RestrictedFilter)
            ?? panic("No filter")

        let factory = getAccount(0xFACTORY_ADDRESS)
            .capabilities.borrow<&CapabilityFactory.Manager>(/public/CapabilityFactory)
            ?? panic("No factory")

        ownedAcct.publishToParent(
            parentAddress: parentAddress,
            factory: factory,
            filter: filter  // Restricts what parent can access
        )

        child.storage.save(<-ownedAcct, to: HybridCustody.OwnedAccountStoragePath)
    }
}
```

### Step 3: Parent Monitors and Tops Up Allowance

```cadence
// Parent checks child balance and tops up if needed
transaction(childAddress: Address, topUpAmount: UFix64) {
    prepare(parent: auth(BorrowValue) &Account) {
        let manager = parent.storage.borrow<
            auth(HybridCustody.Manage) &HybridCustody.Manager
        >(from: HybridCustody.ManagerStoragePath)!

        // Check child balance via script (or borrow capability)
        // If below threshold, send more FLOW
        let parentVault = parent.storage.borrow<
            auth(FungibleToken.Withdraw) &FlowToken.Vault
        >(from: /storage/flowTokenVault)!

        let topUp <- parentVault.withdraw(amount: topUpAmount)

        let childReceiver = getAccount(childAddress)
            .capabilities.borrow<&{FungibleToken.Receiver}>(/public/flowTokenReceiver)
            ?? panic("No receiver")

        childReceiver.deposit(from: <-topUp)
    }
}
```

### Step 4: Revoke Child Access

```cadence
import HybridCustody from 0xHYBRIDCUSTODY

transaction(childAddress: Address) {
    prepare(parent: auth(BorrowValue) &Account) {
        let manager = parent.storage.borrow<
            auth(HybridCustody.Manage) &HybridCustody.Manager
        >(from: HybridCustody.ManagerStoragePath)!

        // Remove child — revokes all delegated capabilities
        manager.removeChild(addr: childAddress)
    }
}
```

## Agent Spawning Child Accounts

### Full Agent Hierarchy Pattern

```
1. Controller Agent generates key pair for child
2. Creates child account (Controller pays)
3. Funds child with FLOW allowance
4. Links child via HybridCustody (restricted filter)
5. Child operates autonomously within constraints
6. Controller monitors via Manager.borrowAccount()
7. Controller can top-up, restrict, or revoke at any time
```

### Combining with Scheduled Transactions

```cadence
// Child agent sets up its own scheduled heartbeat
import FlowTransactionScheduler from 0xSCHEDULER

access(all) resource ChildAgentHandler: FlowTransactionScheduler.TransactionHandler {
    access(FlowTransactionScheduler.Execute) fun executeTransaction() {
        // Child's autonomous logic:
        // - Check parent's instruction queue
        // - Execute delegated tasks
        // - Report results
        // - Reschedule self
    }
}
```

### Combining with COA (EVM Sub-Accounts)

```cadence
// Child agent also gets its own EVM address via COA
import EVM from 0xEVM

transaction {
    prepare(child: auth(SaveValue, IssueStorageCapabilityController) &Account) {
        let coa <- EVM.createCadenceOwnedAccount()
        child.storage.save(<-coa, to: /storage/evm)

        // Now child has both a Cadence account AND an EVM address
        // Parent can monitor both via HybridCustody
    }
}
```

## CapabilityFactory & CapabilityFilter

### CapabilityFilter

Defines which capability types a parent can retrieve from a child:

```cadence
// AllowAllFilter — parent can access everything (use for OwnedAccount)
// AllowlistFilter — parent can only access listed types

// Example: Create filter allowing only FT operations
access(all) resource MyAgentFilter: CapabilityFilter.Filter {
    access(all) fun allowed(cap: Capability): Bool {
        // Only allow FungibleToken.Provider and FungibleToken.Balance
        return cap.getType() == Type<Capability<auth(FungibleToken.Withdraw) &{FungibleToken.Provider}>>()
            || cap.getType() == Type<Capability<&{FungibleToken.Balance}>>()
    }
}
```

### CapabilityFactory

Defines how to safely retrieve capabilities:

```cadence
// Factory creates capabilities with appropriate entitlements
// Registered by type — when parent requests a capability type,
// factory constructs it with correct permissions
```

## Async Linking via Inbox

For linking without requiring both signatures in one transaction:

```cadence
// Step 1: Child publishes capability to inbox
prepare(child: auth(Storage, Capabilities, PublishInboxCapability) &Account) {
    let cap = child.capabilities.account.issue<auth(Storage) &Account>()
    child.inbox.publish(cap, name: "agentLink", recipient: parentAddress)
}

// Step 2: Parent claims from inbox (separate transaction)
prepare(parent: auth(Storage, ClaimInboxCapability) &Account) {
    let cap = parent.inbox.claim<auth(Storage) &Account>(
        "agentLink",
        provider: childAddress
    )!
    // Store in Manager for ongoing access
}
```

## Contract Addresses

| Contract | Testnet | Mainnet |
|---|---|---|
| HybridCustody | `0x294e44e1ec6993c6` | `0xd8a7e05a7ac670c0` |
| CapabilityFactory | `0x294e44e1ec6993c6` | `0xd8a7e05a7ac670c0` |
| CapabilityFilter | `0x294e44e1ec6993c6` | `0xd8a7e05a7ac670c0` |
| CapabilityDelegator | `0x294e44e1ec6993c6` | `0xd8a7e05a7ac670c0` |
| EVM | `0x8c5303eaa26202d6` | `0xe467b9dd11fa00df` |

*Note: Verify addresses against latest deployments at [github.com/onflow/hybrid-custody](https://github.com/onflow/hybrid-custody)*
