const {artifacts, ethers} = require("hardhat");
const fs = require("node:fs");
const path = require("node:path");

async function main() {
  const output = path.resolve(__dirname, "../../backend/deployment.json");
  const chainId = Number((await ethers.provider.getNetwork()).chainId);
  const artifact = await artifacts.readArtifact("CertiChain");
  if (fs.existsSync(output)) {
    const saved = JSON.parse(fs.readFileSync(output, "utf8"));
    const receipt = await ethers.provider.getTransactionReceipt(saved.deploymentTx);
    const code = await ethers.provider.getCode(saved.address);
    if (chainId !== saved.chainId || receipt?.contractAddress !== saved.address ||
        receipt.blockNumber !== saved.block || receipt.blockHash !== saved.blockHash ||
        code !== artifact.deployedBytecode) {
      throw new Error("Saved deployment does not match this chain or contract build. Restore the matching database, Ethereum data, and deployment.json together.");
    }
    console.log("Using existing CertiChain deployment", saved.address);
    return;
  }
  const [owner] = await ethers.getSigners();
  const contract = await ethers.deployContract("CertiChain", [owner.address]);
  const receipt = await contract.deploymentTransaction().wait();
  const config = {
    address: await contract.getAddress(), abi: artifact.abi, chainId,
    deploymentTx: receipt.hash, block: receipt.blockNumber, blockHash: receipt.blockHash,
  };
  const temporary = output + ".tmp";
  fs.writeFileSync(temporary, JSON.stringify(config, null, 2));
  fs.renameSync(temporary, output);
  console.log("CertiChain deployed at", config.address);
}
main().catch(error => { console.error(error); process.exitCode = 1; });