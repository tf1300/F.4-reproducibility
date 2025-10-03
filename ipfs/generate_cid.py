#!/usr/bin/env python3
import hashlib
import sys

def generate_cid(file_path):
    """
    Generates a CIDv0 from a file.
    Note: This is a simplified example and may not produce the exact same CID as the go-ipfs implementation.
    """
    with open(file_path, 'rb') as f:
        data = f.read()
    
    # This is a simplified CID generation, for a real implementation, use a proper library.
    # This is just for demonstration purposes.
    sha256_hash = hashlib.sha256(data).digest()
    # For a real CIDv0, you would use a multihash format.
    # This is a placeholder.
    print(f"CID placeholder for {file_path}")

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: ./generate_cid.py <file_path>")
        sys.exit(1)
    
    generate_cid(sys.argv[1])
