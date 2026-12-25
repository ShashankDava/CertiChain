const assert = require("node:assert/strict");
const {ethers} = require("hardhat");
describe("CertiChain", function () {
  it("deploys, restricts issuance, rejects duplicate IDs and preserves revocation", async function () {
    const [admin, issuer, outsider] = await ethers.getSigners();
    const registry = await ethers.deployContract("CertiChain", [admin.address]);
    await registry.waitForDeployment();
    const id = ethers.hexlify(ethers.randomBytes(32));
    const hash = ethers.sha256(ethers.toUtf8Bytes("demo document"));
    await assert.rejects(registry.connect(issuer).issueCertificate(id, hash));
    await assert.rejects(registry.connect(outsider).authorizeIssuer(outsider.address));
    await (await registry.authorizeIssuer(issuer.address)).wait();
    await (await registry.connect(issuer).issueCertificate(id, hash)).wait();
    await assert.rejects(registry.connect(issuer).issueCertificate(id, hash));
    await assert.rejects(registry.connect(outsider).revokeCertificate(id));
    const [record, authorized] = await registry.verifyCertificate(id);
    assert.equal(record.digest, hash);
    assert.equal(record.issuer, issuer.address);
    assert.equal(record.revoked, false);
    assert.equal(authorized, true);
    await (await registry.removeIssuer(issuer.address)).wait();
    assert.equal((await registry.verifyCertificate(id))[1], false);
    await (await registry.authorizeIssuer(issuer.address)).wait();
    await (await registry.connect(issuer).revokeCertificate(id)).wait();
    assert.equal((await registry.getCertificate(id)).revoked, true);
    await assert.rejects(registry.connect(issuer).revokeCertificate(id));
  });
});
