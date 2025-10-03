import { expect } from "chai";
import { ethers } from "hardhat";

describe("Gas bounds", () => {
  it("gas per event stays under ~80k", async () => {
    const [deployer, ...signers] = await ethers.getSigners();
    const RoyaltySplit = await ethers.getContractFactory("RoyaltySplit", deployer);
    const splitter = await RoyaltySplit.deploy();
    await splitter.waitForDeployment();

    const Ns = [1, 2, 4, 8, 16];
    for (const N of Ns) {
      const sources = Array(N).fill(0).map((_, i) => signers[i % signers.length].address);
      const millis = Array(N).fill(1000);

      const tx = await splitter.reportMatch(1, sources, millis);
      const rc = await tx.wait();
      const gasPerEvent = Math.floor(Number(rc!.gasUsed) / N);
      expect(gasPerEvent, `N=${N}`).to.be.lessThan(80_000);
    }
  });
});