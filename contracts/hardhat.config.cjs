require('dotenv').config({ path: '../.env' });
require("@nomicfoundation/hardhat-toolbox");

console.log("Loading RPC URL:", process.env.SEPOLIA_RPC_URL ? "Set" : "Not set");

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
  solidity: "0.8.23",
  defaultNetwork: "hardhat",
  networks: {
    hardhat: { chainId: 31337 },
    localhost: { url: "http://127.0.0.1:8545" },
    sepolia: {
      url: process.env.SEPOLIA_RPC_URL || "https://rpc.sepolia.org",
      accounts: process.env.DEPLOYER_PK ? [process.env.DEPLOYER_PK] : [],
      chainId: 11155111,
      gasPrice: "auto",
      timeout: 120000,
      confirmations: 2
    }
  }
};
