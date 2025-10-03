import { expect } from "chai";
import { ethers } from "hardhat";

describe("gas-bench", function () {
  it("reportMatch gas grid", async function () {
    const [deployer, ...signers] = await ethers.getSigners();
    const Splitter = await ethers.getContractFactory("RoyaltySplit");
    const dummyHash = "0x00000000000000000000000000000001";
    const dummyWallets = [deployer.address];
    const dummyBps = [10000];
    const splitter = await Splitter.deploy(dummyHash, dummyWallets, dummyBps, 1);
    await splitter.waitForDeployment();

    const tokenId = 1;
    const grid = [1, 2, 4, 8, 16]; // adjust if MAX_SOURCES smaller
    for (const n of grid) {
      // If contract enforces MAX_SOURCES, skip values above it
      const max = await splitter.MAX_SOURCES?.().catch(() => null);
      if (max && n > Number(max)) continue;

      const sources = signers.slice(0, n).map(s => s.address);
      const millis  = Array(n).fill(1000);

      const tx = await splitter.reportMatch(tokenId, sources, millis);
      const rc = await tx.wait();
      const gasUsed = rc?.gasUsed?.toString() ?? "0";

      // JSONL with a unique prefix so we can grep safely
      console.log('<GAS>', JSON.stringify({
        operation: `reportMatch_${n}`,
        gas_used: gasUsed
      }));
    }
  });
});