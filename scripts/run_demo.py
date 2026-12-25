"""Drive the running demo through Vite's API proxy and a local Ethereum node."""
from io import BytesIO
from pathlib import Path
import requests
from web3 import Web3
from web3.exceptions import Web3RPCError

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:5173"
PASSWORD = "DemoCertiChain!2026"

def call(client, path, method="GET", **kwargs):
    headers = {"X-CSRF-TOKEN": client.cookies.get("csrf_access_token", "")}
    response = client.request(method, URL+"/api"+path, headers=headers, timeout=15, **kwargs)
    if not response.ok:
        raise RuntimeError(f"{method} {path}: {response.status_code} {response.text}")
    return response

def login(role, email=None):
    client = requests.Session()
    call(client,"/auth/login","POST",json={"email":email or f"{role}@certichain.example","password":PASSWORD})
    return client

def main():
    page = requests.get(URL+"/verify",timeout=15)
    page.raise_for_status()
    assert '<div id="root">' in page.text
    admin, college, student, recruiter = (login(role) for role in ("super","college","student","hr"))
    config = call(admin,"/chain").json()
    web3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545",request_kwargs={"timeout":10}))
    assert web3.eth.chain_id == config["chainId"] == 31337
    owner, wallet = web3.eth.accounts[:2]
    contract = web3.eth.contract(address=config["address"],abi=config["abi"])
    profile = call(college,"/auth/me").json()
    site = next(item for item in call(admin,"/institutions").json() if item["name"]==profile["institution"])
    if site["wallet"] not in (None,wallet):
        raise RuntimeError("The demo institution is assigned to a different wallet. Use a fresh demo database.")
    if not site["wallet"]:
        challenge = call(college,"/wallet/challenge","POST",json={"wallet":wallet}).json()["message"]
        try:
            signature = web3.manager.request_blocking("personal_sign",[Web3.to_hex(text=challenge),wallet])
        except Web3RPCError:
            signature = Web3.to_hex(web3.eth.sign(wallet,text=challenge))
        call(college,"/wallet/confirm","POST",json={"signature":signature})

    def mined(function, sender):
        receipt = web3.eth.wait_for_transaction_receipt(function.transact({"from":sender}),timeout=15)
        assert receipt.status == 1
        return Web3.to_hex(receipt.transactionHash)

    tx = mined(contract.functions.authorizeIssuer(wallet),owner)
    call(admin,f'/institutions/{site["id"]}',"POST",json={"action":"authorize","tx":tx})
    if not any(item["roll"]=="DEMO-002" for item in call(college,"/students").json()):
        call(college,"/students","POST",json={"name":"Riley Cedar","email":"riley@certichain.example",
                                             "password":PASSWORD,"roll":"DEMO-002"})

    new_student = login("student","riley@certichain.example")
    samples = ROOT/"sample-data"
    with (samples / "students.csv").open("rb") as spreadsheet:
        batch = call(college, "/certificates/bulk", "POST",
                     files={"file": ("students.csv", spreadsheet, "text/csv")}).json()
    batch_ids = {draft["id"] for draft in batch}
    assert len(batch) == len(batch_ids) == 2
    for draft in batch:
        identifier = draft["id"]
        assert draft["status"] == "pending"
        mined(contract.functions.issueCertificate(identifier, draft["digest"]), wallet)
        synced = call(college, f"/certificates/{identifier}/sync", "POST").json()
        assert synced["status"] == "issued"
        lookup = call(recruiter, "/verify", "POST", json={"id": identifier}).json()
        assert lookup["status"] == "record_active"
    visible = {item["id"] for item in call(student, "/certificates").json()}
    assert batch_ids <= visible
    print("Bulk CSV demo passed: two distinct certificates signed, synced and visible to the student.")

    for filename, revoke in (("original-certificate.pdf",False),("revoked-certificate.pdf",True)):
        draft = call(college,"/certificates","POST",json={"roll":"DEMO-001" if revoke else "DEMO-002","course":"Bachelor of Science",
                     "branch":"Information Systems","cgpa":"9.20","year":"2026"}).json()
        identifier = draft["id"]
        path = "/certificates/"+identifier
        mined(contract.functions.issueCertificate(identifier,draft["digest"]),wallet)
        call(college,path+"/sync","POST")
        recipient = student if revoke else new_student
        pdf = call(recipient,path+"/pdf").content
        qr = call(recipient,path+"/qr").content
        assert qr.startswith(b"\x89PNG")
        if not revoke:
            (ROOT/".runtime"/"demo-qr.png").write_bytes(qr)
        assert call(recruiter,"/verify","POST",json={"id":identifier,"method":"qr"}).json()["status"]=="record_active"

        def verify(contents):
            return call(recruiter,"/verify","POST",files={"file":("cert.pdf",BytesIO(contents),"application/pdf")}).json()["status"]

        assert verify(pdf)=="active"
        if revoke:
            mined(contract.functions.revokeCertificate(identifier),wallet)
            call(college,path+"/sync","POST")
            assert verify(pdf)=="revoked"
        else:
            modified = pdf+b"\n% CertiChain demo modification\n"
            assert verify(modified)=="mismatch"
            (samples/"modified-certificate.pdf").write_bytes(modified)
        (samples/filename).write_bytes(pdf)
        print(f"{filename}: {identifier}")
    print("Demo passed through the Vite proxy: approval, issuance, download, QR lookup, PDF modification and revocation.")

if __name__=="__main__":
    main()
