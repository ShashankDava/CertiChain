const fs = require("node:fs");
const path = require("node:path");
const ganache = require("ganache");

const runtime = path.resolve(__dirname, "../../.runtime");
const stop = path.join(runtime, "chain.stop");
const database = path.join(runtime, "ethereum");
const server = ganache.server({
  database: {dbPath: database},
  chain: {chainId: 31337, networkId: 31337, hardfork: "shanghai"},
  wallet: {deterministic: true},
  logging: {quiet: true},
});

async function main() {
  fs.mkdirSync(runtime, {recursive: true});
  await server.listen(8545, "127.0.0.1");
  console.log("Persistent development Ethereum JSON-RPC listening at http://127.0.0.1:8545");
  console.log("These deterministic wallets are exclusively for local test ETH.");
  Object.entries(server.provider.getInitialAccounts()).slice(0, 2).forEach(([address, account], index) => {
    console.log(`Account #${index} ${address} private key ${account.secretKey}`);
  });
  let closing = false;
  async function shutdown() {
    if (closing) return;
    closing = true;
    clearInterval(timer);
    await server.close();
    if (fs.existsSync(stop)) fs.unlinkSync(stop);
  }
  const timer = setInterval(() => {
    if (fs.existsSync(stop)) shutdown().catch(error => { console.error(error); process.exitCode = 1; });
  }, 300);
  process.once("SIGINT", shutdown);
  process.once("SIGTERM", shutdown);
}
main().catch(error => { console.error(error); process.exitCode = 1; });
