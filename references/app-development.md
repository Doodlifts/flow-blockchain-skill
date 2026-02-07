# Flow App Development Reference

Complete guide to building, testing, deploying, and maintaining Flow applications.

## Project Setup

### Initialize

```bash
flow init my-project
cd my-project
```

Creates:
```
my-project/
├── flow.json              # Central config
├── emulator-account.pkey  # Default emulator key
└── cadence/
    ├── contracts/         # Smart contracts (.cdc)
    ├── scripts/           # Read-only queries (.cdc)
    ├── transactions/      # State-modifying tx (.cdc)
    └── tests/             # Test files (*_test.cdc)
```

### flow.json Configuration

```json
{
  "networks": {
    "emulator": { "host": "127.0.0.1:3569" },
    "testnet": { "host": "access.devnet.nodes.onflow.org:9000" },
    "mainnet": { "host": "access.mainnet.nodes.onflow.org:9000" }
  },
  "accounts": {
    "emulator-account": {
      "address": "0xf8d6e0586b0a20c7",
      "key": "emulator-account.pkey"
    },
    "testnet-account": {
      "address": "0x...",
      "key": "testnet.pkey"
    }
  },
  "contracts": {
    "MyContract": {
      "source": "./cadence/contracts/MyContract.cdc"
    },
    "FungibleToken": {
      "source": "./cadence/contracts/FungibleToken.cdc",
      "aliases": {
        "emulator": "0xee82856bf20e2aa6",
        "testnet": "0x9a0766d93b6608b7",
        "mainnet": "0xf233dcee88fe0abe"
      }
    }
  },
  "deployments": {
    "emulator": {
      "emulator-account": ["MyContract"]
    },
    "testnet": {
      "testnet-account": ["MyContract"]
    }
  }
}
```

**Contract aliases** map standard contracts to their pre-deployed addresses per network. When deploying, the CLI automatically resolves `import FungibleToken from 0x...` using aliases for the target network.

### Dependency Manager

```bash
flow dependencies install                    # Install all deps from flow.json
flow dependencies install specific-dep       # Install specific dependency
```

Manages sub-dependencies automatically and adds aliases to flow.json.

## Local Development (Emulator)

### Start the Emulator

```bash
flow emulator start                    # Default: localhost:3569
flow emulator --fork mainnet           # Fork mainnet state locally
```

### Dev Wallet (for testing authentication)

The Dev Wallet runs on `http://localhost:8701` for local wallet discovery:

```javascript
fcl.config({
  "accessNode.api": "http://127.0.0.1:8080",
  "discovery.wallet": "http://localhost:8701/fcl/authenticate"
})
```

### Local Development Workflow

```bash
# Terminal 1: Start emulator
flow emulator start

# Terminal 2: Deploy contracts
flow project deploy

# Terminal 3: Run tests
flow test

# Execute a script
flow scripts execute cadence/scripts/get_balance.cdc

# Send a transaction
flow transactions send cadence/transactions/transfer.cdc \
  --signer emulator-account
```

### Emulator Features

- **Snapshots**: Save and restore emulator state by name
- **Persistent state**: State persists across restarts
- **Fork mode**: Mirror mainnet/testnet state locally for testing

## Testing

### Cadence Testing Framework

All files ending in `_test.cdc` are discovered automatically:

```bash
flow test                              # Run all tests
flow test --cover                      # Run with code coverage
flow test --covercode contracts        # Coverage for contracts only
```

### Test Structure

```cadence
import Test

access(all) fun setup() {
    // Runs once before all tests
    // Deploy contracts, create accounts, seed state
}

access(all) fun beforeEach() {
    // Runs before each test case
}

access(all) fun test_balanceIsZeroOnInit() {
    let balance = executeScript("get_balance.cdc", [testAddr])
    Test.assertEqual(balance, 0.0 as UFix64)
}

access(all) fun test_canDeposit() {
    let result = executeTransaction("deposit.cdc", [100.0], [signer])
    Test.expect(result, Test.beSucceeded())
}

access(all) fun test_transferEmitsEvent() {
    let result = executeTransaction("transfer.cdc", [50.0, recipient], [signer])
    Test.expect(result, Test.beSucceeded())

    // Assert events were emitted
    let events = result.events
    Test.assert(events.length > 0)
}

access(all) fun test_withdrawFailsWithInsufficientBalance() {
    let result = executeTransaction("withdraw.cdc", [1000000.0], [signer])
    Test.expect(result, Test.beFailed())
}

access(all) fun afterEach() {
    // Runs after each test case
}

access(all) fun tearDown() {
    // Runs once after all tests
}
```

### Assertions

```cadence
Test.assertEqual(a, b)              // Assert equality
Test.expect(value, Test.beNil())    // Assert nil
Test.expect(value, Test.beEmpty())  // Assert empty
Test.expect(arr, Test.contain(x))   // Assert contains
Test.assert(condition)              // Assert truthy
Test.expect(result, Test.beSucceeded())  // Transaction succeeded
Test.expect(result, Test.beFailed())     // Transaction failed
```

## Deployment

### Deploy to Emulator (local, free)

```bash
flow project deploy
```

### Deploy to Testnet

```bash
# 1. Create testnet account (or use faucet: testnet-faucet.onflow.org)
# 2. Add to flow.json accounts section
# 3. Deploy
flow project deploy --network=testnet
```

### Deploy to Mainnet

```bash
flow project deploy --network=mainnet
```

### Update Existing Contracts

```bash
flow project deploy --update
```

### Individual Contract Operations

```bash
flow accounts add-contract MyContract ./cadence/contracts/MyContract.cdc \
  --signer testnet-account --network testnet

flow accounts update-contract MyContract ./cadence/contracts/MyContract.cdc \
  --signer testnet-account --network testnet
```

### Deployment Order

The CLI resolves dependencies and deploys in the correct order automatically. Dependencies (via `import` statements) are deployed before contracts that depend on them.

## Contract Upgrade Rules

### Allowed Changes

- Adding new fields to resource/struct types
- Adding new functions
- Adding new contract-level declarations (resources, structs, events)
- Adding new interfaces to conformance lists
- Changing function bodies (implementation logic)

### Prohibited Changes

- Removing existing stored type declarations
- Changing field types on existing resources/structs
- Removing fields from existing types
- Changing resource identifiers that are already in storage
- Removing enum cases

### Removed Type Pragma

When removing a type, use the pragma to prevent future name collisions:

```cadence
#removedType(OldResource)
// OldResource can never be declared again in this contract
```

Once added, `#removedType` can never be removed.

### Upgrade Best Practices

- Test upgrades thoroughly against existing storage state
- Use emulator fork mode to test against real data
- Never change field types — add new fields instead
- Keep storage paths consistent across versions
- Stage upgrades using `MigrationContractStaging` for network upgrades

## Token Standards

### FungibleToken (Custom Token)

Core contract addresses:
| Contract | Testnet | Mainnet |
|---|---|---|
| FungibleToken | `0x9a0766d93b6608b7` | `0xf233dcee88fe0abe` |
| FlowToken | `0x7e60df042a9c0868` | `0x1654653399040a61` |
| FungibleTokenMetadataViews | `0x9a0766d93b6608b7` | `0xf233dcee88fe0abe` |

```cadence
import FungibleToken from 0xFUNGIBLETOKEN
import FungibleTokenMetadataViews from 0xFUNGIBLETOKENMETADATA

access(all) contract MyToken: FungibleToken {
    access(all) var totalSupply: UFix64

    access(all) resource Vault: FungibleToken.Vault {
        access(all) var balance: UFix64

        init(balance: UFix64) {
            self.balance = balance
        }

        access(FungibleToken.Withdraw) fun withdraw(amount: UFix64): @{FungibleToken.Vault} {
            self.balance = self.balance - amount
            return <- create Vault(balance: amount)
        }

        access(all) fun deposit(from: @{FungibleToken.Vault}) {
            let vault <- from as! @MyToken.Vault
            self.balance = self.balance + vault.balance
            vault.balance = 0.0
            destroy vault
        }

        access(all) fun createEmptyVault(): @{FungibleToken.Vault} {
            return <- create Vault(balance: 0.0)
        }
    }

    access(all) fun createEmptyVault(): @{FungibleToken.Vault} {
        return <- create Vault(balance: 0.0)
    }

    init() {
        self.totalSupply = 1000000.0
        let vault <- create Vault(balance: self.totalSupply)
        self.account.storage.save(<-vault, to: /storage/myTokenVault)
    }
}
```

Key differences from Ethereum ERC-20:
- **No approve pattern** — tokens are deposited directly into Vaults
- **Custom receivers** — execute code on token receipt
- **Resource semantics** — tokens can't be duplicated or lost

### NonFungibleToken (NFT)

Core contract addresses:
| Contract | Testnet | Mainnet |
|---|---|---|
| NonFungibleToken | `0x631e88ae7f1d7c20` | `0x1d7e57aa55817448` |
| MetadataViews | `0x631e88ae7f1d7c20` | `0x1d7e57aa55817448` |
| ViewResolver | `0x631e88ae7f1d7c20` | `0x1d7e57aa55817448` |

```cadence
import NonFungibleToken from 0xNONFUNGIBLETOKEN
import MetadataViews from 0xMETADATAVIEWS
import ViewResolver from 0xVIEWRESOLVER

access(all) contract MyNFT: NonFungibleToken {
    access(all) var totalSupply: UInt64

    access(all) event Minted(id: UInt64, metadata: {String: String})

    access(all) let CollectionStoragePath: StoragePath
    access(all) let CollectionPublicPath: PublicPath
    access(all) let MinterStoragePath: StoragePath

    access(all) resource NFT: NonFungibleToken.NFT {
        access(all) let id: UInt64
        access(all) let name: String
        access(all) let description: String
        access(all) let thumbnail: String

        init(name: String, description: String, thumbnail: String) {
            self.id = MyNFT.totalSupply
            self.name = name
            self.description = description
            self.thumbnail = thumbnail
            MyNFT.totalSupply = MyNFT.totalSupply + 1
        }

        access(all) fun getViews(): [Type] {
            return [Type<MetadataViews.Display>()]
        }

        access(all) fun resolveView(_ view: Type): AnyStruct? {
            switch view {
                case Type<MetadataViews.Display>():
                    return MetadataViews.Display(
                        name: self.name,
                        description: self.description,
                        thumbnail: MetadataViews.HTTPFile(url: self.thumbnail)
                    )
            }
            return nil
        }
    }

    access(all) resource Collection: NonFungibleToken.Collection {
        access(all) var ownedNFTs: @{UInt64: {NonFungibleToken.NFT}}

        init() {
            self.ownedNFTs <- {}
        }

        access(all) fun deposit(token: @{NonFungibleToken.NFT}) {
            let nft <- token as! @MyNFT.NFT
            self.ownedNFTs[nft.id] <-! nft
        }

        access(NonFungibleToken.Withdraw) fun withdraw(withdrawID: UInt64): @{NonFungibleToken.NFT} {
            let token <- self.ownedNFTs.remove(key: withdrawID)
                ?? panic("NFT not found in collection")
            return <- token
        }

        access(all) fun getIDs(): [UInt64] {
            return self.ownedNFTs.keys
        }

        access(all) fun borrowNFT(_ id: UInt64): &{NonFungibleToken.NFT}? {
            return &self.ownedNFTs[id]
        }

        access(all) fun createEmptyCollection(): @{NonFungibleToken.Collection} {
            return <- create Collection()
        }
    }

    access(all) resource NFTMinter {
        access(all) fun mintNFT(
            name: String,
            description: String,
            thumbnail: String
        ): @MyNFT.NFT {
            let nft <- create NFT(
                name: name,
                description: description,
                thumbnail: thumbnail
            )
            emit Minted(id: nft.id, metadata: {"name": name})
            return <- nft
        }
    }

    access(all) fun createEmptyCollection(): @{NonFungibleToken.Collection} {
        return <- create Collection()
    }

    init() {
        self.totalSupply = 0
        self.CollectionStoragePath = /storage/myNFTCollection
        self.CollectionPublicPath = /public/myNFTCollection
        self.MinterStoragePath = /storage/myNFTMinter

        let collection <- create Collection()
        self.account.storage.save(<-collection, to: self.CollectionStoragePath)

        let minter <- create NFTMinter()
        self.account.storage.save(<-minter, to: self.MinterStoragePath)
    }
}
```

### MetadataViews

Standard views every NFT should implement:

```cadence
// Display view — name, description, thumbnail
MetadataViews.Display(
    name: "My NFT",
    description: "A cool NFT",
    thumbnail: MetadataViews.HTTPFile(url: "https://...")
)

// Collection display — collection-level metadata
MetadataViews.NFTCollectionDisplay(
    name: "My Collection",
    description: "...",
    externalURL: MetadataViews.ExternalURL("https://..."),
    squareImage: MetadataViews.Media(...),
    bannerImage: MetadataViews.Media(...),
    socials: {"twitter": MetadataViews.ExternalURL("https://...")}
)

// Royalties
MetadataViews.Royalties(cutInfos: [
    MetadataViews.Royalty(
        receiver: royaltyCapability,
        cut: 0.05,
        description: "Creator royalty"
    )
])

// Traits — key-value attributes
MetadataViews.Traits(traits: [
    MetadataViews.Trait(name: "Background", value: "Blue", rarity: nil)
])

// Rarity
MetadataViews.Rarity(score: 85.5, max: 100.0, description: "Legendary")
```

### Burner Standard

For custom destruction logic:

```cadence
import Burner from 0xBURNER

access(all) resource MyResource: Burner.Burnable {
    access(contract) fun burnCallback() {
        // Custom cleanup on destruction
        // Emit events, update counters, etc.
    }
}

// Use Burner.burn() instead of destroy
Burner.burn(<- myResource)
```

## Full-Stack App Architecture

### Recommended Stack

```
Frontend (React/Next.js)
├── @onflow/react-sdk      ← React hooks (recommended)
├── @onflow/fcl             ← Core Flow Client Library
└── @onflow/typedefs        ← Type definitions

Contracts (Cadence)
├── contracts/              ← Smart contracts
├── scripts/                ← Read-only queries
├── transactions/           ← State modifications
└── tests/                  ← Test suite

Config
└── flow.json               ← Networks, accounts, deployments
```

### Frontend: React SDK Integration

```jsx
import { FlowProvider, useFlowQuery, useFlowMutate, useFlowCurrentUser }
  from "@onflow/react-sdk"

// 1. Wrap app with provider
function App() {
  return (
    <FlowProvider config={{
      accessNodeUrl: "https://rest-mainnet.onflow.org",
      flowNetwork: "mainnet",
      appDetailTitle: "My Flow App",
    }}>
      <MyApp />
    </FlowProvider>
  )
}

// 2. Authenticate users
function AuthButton() {
  const { user, authenticate, unauthenticate } = useFlowCurrentUser()

  if (user?.loggedIn) {
    return <button onClick={unauthenticate}>Logout {user.addr}</button>
  }
  return <button onClick={authenticate}>Connect Wallet</button>
}

// 3. Read on-chain state
function Balance({ address }) {
  const { data: balance, isLoading } = useFlowQuery({
    cadence: `
      import FlowToken from 0x1654653399040a61
      import FungibleToken from 0xf233dcee88fe0abe
      access(all) fun main(addr: Address): UFix64 {
        let account = getAccount(addr)
        let vaultRef = account.capabilities.borrow<&{FungibleToken.Balance}>(
          /public/flowTokenBalance
        ) ?? panic("No balance")
        return vaultRef.balance
      }
    `,
    args: (arg, t) => [arg(address, t.Address)],
    enabled: !!address,
  })

  if (isLoading) return <span>Loading...</span>
  return <span>{balance} FLOW</span>
}

// 4. Send transactions
function TransferButton() {
  const { mutate: transfer, isPending } = useFlowMutate()

  const handleTransfer = () => {
    transfer({
      cadence: `
        import FungibleToken from 0xf233dcee88fe0abe
        import FlowToken from 0x1654653399040a61
        transaction(amount: UFix64, to: Address) {
          let vault: @{FungibleToken.Vault}
          prepare(signer: auth(BorrowValue) &Account) {
            let vaultRef = signer.storage.borrow<auth(FungibleToken.Withdraw) &FlowToken.Vault>(
              from: /storage/flowTokenVault
            ) ?? panic("No vault")
            self.vault <- vaultRef.withdraw(amount: amount)
          }
          execute {
            let receiver = getAccount(to)
              .capabilities.borrow<&{FungibleToken.Receiver}>(/public/flowTokenReceiver)
              ?? panic("No receiver")
            receiver.deposit(from: <-self.vault)
          }
        }
      `,
      args: (arg, t) => [arg("10.0", t.UFix64), arg("0x01cf0e2f2f715450", t.Address)],
      limit: 1000,
    })
  }

  return <button onClick={handleTransfer} disabled={isPending}>
    {isPending ? "Sending..." : "Transfer 10 FLOW"}
  </button>
}
```

### Transaction Status Codes

| Code | Status | Meaning | UI Recommendation |
|---|---|---|---|
| 0 | Unknown | Not yet known | Show spinner |
| 1 | Pending | Submitted, awaiting block | Show "Submitting..." |
| 2 | Finalized | In block, not executed | Show "Processing..." |
| 3 | Executed | Code ran, not sealed | **Refetch data here** for faster UI |
| 4 | Sealed | Immutable, fully complete | Show "Complete!" |

Best practice: refetch UI data at status 3 (Executed) for faster perceived performance, rather than waiting for seal.

### Event-Driven Patterns

**Emitting events from contracts:**

```cadence
access(all) event Transfer(from: Address?, to: Address?, amount: UFix64)
access(all) event NFTMinted(id: UInt64, name: String)

// In function:
emit Transfer(from: signer.address, to: recipient, amount: amount)
```

**Subscribing from frontend:**

```javascript
// Real-time events
fcl.events("A.0x1654653399040a61.FlowToken.TokensWithdrawn").subscribe((event) => {
  console.log("Withdrawal:", event.data)
})

// Historical events
const events = await fcl.send([
  fcl.getEventsAtBlockHeightRange(
    "A.0x1654653399040a61.FlowToken.TokensWithdrawn",
    startHeight, endHeight
  )
]).then(fcl.decode)
```

**React SDK hook:**

```jsx
const { events } = useFlowEvents({
  eventType: "A.0x1654653399040a61.FlowToken.TokensWithdrawn",
  enabled: true,
})
```

## Flow CLI Command Reference

### Project & Config
```bash
flow init [project-name]          # Initialize project
flow init --config-only           # Config file only
flow project deploy               # Deploy all contracts
flow project deploy --update      # Update existing contracts
flow project deploy --network=testnet
flow dependencies install         # Install dependencies
flow config                       # View config
```

### Accounts
```bash
flow accounts create              # Create new account
flow accounts get <address>       # Get account info
flow accounts add-contract <name> <file>     # Deploy single contract
flow accounts update-contract <name> <file>  # Update single contract
```

### Keys
```bash
flow keys generate                # Generate new key pair
flow keys decode <key>            # Decode public key
```

### Scripts & Transactions
```bash
flow scripts execute <file> [args]     # Run read-only script
flow transactions send <file> [args]   # Send transaction
flow transactions build <file>        # Build without sending
flow transactions sign <file>         # Sign built transaction
flow transactions get <txid>          # Get transaction details
```

### Blocks & Events
```bash
flow blocks get latest            # Get latest block
flow blocks get <id>              # Get block by ID
flow events get <type>            # Query events by type
```

### Emulator
```bash
flow emulator start               # Start local emulator
flow emulator --fork mainnet      # Fork mainnet locally
```

### Testing & Quality
```bash
flow test                         # Run all *_test.cdc files
flow test --cover                 # With coverage report
flow test --covercode contracts   # Coverage for contracts only
flow lint                         # Lint Cadence code
```

## Key Resources

- Flow Developer Portal: https://developers.flow.com
- Cadence Language Docs: https://cadence-lang.org/docs
- Flow CLI Reference: https://developers.flow.com/build/tools/flow-cli
- React SDK: https://developers.flow.com/build/tools/react-sdk
- Cadence Testing: https://developers.flow.com/build/cadence/smart-contracts/testing
- Contract Deployment: https://developers.flow.com/build/cadence/smart-contracts/deploying
- MetadataViews: https://developers.flow.com/build/cadence/advanced-concepts/metadata-views
- Flow Emulator: https://developers.flow.com/build/tools/emulator
- Testnet Faucet: https://testnet-faucet.onflow.org
