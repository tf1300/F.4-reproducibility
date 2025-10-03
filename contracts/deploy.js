const { ethers, network } = require("hardhat");
(async () => {
  const [deployer] = await ethers.getSigners();
  console.log(`Deployer: ${deployer.address} on ${network.name}`);
  const F = await ethers.getContractFactory("AttributionLog");
  const c = await F.deploy(); await c.waitForDeployment();
  console.log("AttributionLog:", await c.getAddress());
  console.log("tx:", c.deploymentTransaction()?.hash ?? "(n/a)");
})().catch(e => { console.error(e); process.exit(1); });
