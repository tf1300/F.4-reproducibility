// SPDX-License-Identifier: MIT
pragma solidity ^0.8.23;

contract AttributionLog {
    event EvidenceAnchored(
        uint256 indexed tokenId,
        address indexed splitVault,
        bytes32 splitFileHash,
        bytes32 manifestHash,
        uint256 keyVersion
    );

    function anchor(
        uint256 tokenId,
        address splitVault,
        bytes32 splitFileHash,
        bytes32 manifestHash,
        uint256 keyVersion
    ) external {
        emit EvidenceAnchored(tokenId, splitVault, splitFileHash, manifestHash, keyVersion);
    }
}
