#!/bin/bash
# Script to verify a transaction on-chain
# Usage: ./verify_transaction.sh <transaction_hash>
cast tx $1 --rpc-url https://sepolia.infura.io/v3/YOUR_KEY
