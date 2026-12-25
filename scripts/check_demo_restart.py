"""Verify that locally issued demo fixtures survived restarting all services."""
import re
from web3 import Web3
from run_demo import ROOT, call, login

def main():
    college = login("college")
    verifier = login("hr")
    chain = call(college,"/chain").json()
    web3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545",request_kwargs={"timeout":10}))
    deployment = web3.eth.get_transaction_receipt(chain["deploymentTx"])
    assert deployment.contractAddress == chain["address"]
    assert Web3.to_hex(deployment.blockHash) == chain["blockHash"]
    certificates = {item["id"]:item for item in call(college,"/certificates").json()}
    samples = ROOT/"sample-data"
    for name, expected in (("original","active"),("modified","mismatch"),("revoked","revoked")):
        file = samples/f"{name}-certificate.pdf"
        original = file.read_bytes()
        identifier = re.search(rb"CertiChain ID (0x[a-fA-F0-9]{64})",original)[1].decode()
        result = call(verifier,"/verify","POST",files={"file":(file.name,original,"application/pdf")}).json()
        assert result["status"] == expected, result
        certificate = certificates[identifier]
        receipt = web3.eth.get_transaction_receipt(certificate["issueTx"])
        assert receipt.status == 1 and result["tx"] == certificate["issueTx"]
        if expected == "revoked":
            assert web3.eth.get_transaction_receipt(certificate["revokeTx"]).status == 1
        if expected != "mismatch":
            assert call(college,"/certificates/"+identifier+"/pdf").content == original
    assert call(verifier,"/verify","POST",json={"id":"0x"+"ff"*32}).json()["status"] == "missing"
    print("Persistent registry and database match: same deployment, original PDF bytes, issuance and revocation receipts, and all four verification outcomes.")

if __name__=="__main__":
    main()
