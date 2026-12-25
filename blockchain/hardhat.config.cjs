require("@nomicfoundation/hardhat-ethers");
const {subtask} = require("hardhat/config");
const {TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD} = require("hardhat/builtin-tasks/task-names");
subtask(TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD).setAction(async ({solcVersion}, hre, next) =>
  solcVersion === "0.8.28"
    ? {compilerPath: require.resolve("solc/soljson.js"), isSolcJs: true, version: solcVersion, longVersion: require("solc").version()}
    : next());
module.exports = {solidity: "0.8.28"};