# System Architecture

## Pipeline Flow
1. Oracle attestation (ECDSA signature, address 0x742d35Cc...)
2. IPFS persistence (CID generation, pinning)
3. Smart contract call (registerEvidence function)
4. Registry anchoring (EvidenceRegistered event)

## Implementation
- Network: Sepolia testnet (chain ID 11155111)
- Contract: 0x0149DeE97Ef623b83B6BdF31A659EF107F671Bd5
- Gas: 27,023 base + 4,027 per source
- IPFS: Kubo v17, single-node (proof-of-concept)

## Success Rate
- Measured: 35/36 operations (97.2%)
- Conservative estimate: μ=0.913 (6% buffer)
- Failure: 1 IPFS timeout (recovered on retry)

## Data Flow
Track → Watermark → Oracle sign → IPFS store →
Smart contract → Event log → Transaction hash

## GDPR Design
- On-chain: Pseudonymous wallet addresses + basis points
- Off-chain: Track_id → creator_name mappings (erasable)
- Split allows Article 17 compliance
