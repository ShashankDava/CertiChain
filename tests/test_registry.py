from io import BytesIO
import json
import os
import re
from pathlib import Path
import sys

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import create_app
from models import db

PASSWORD = "DemoCertiChain!2026"

@pytest.fixture()
def app(tmp_path):
    application = create_app({
        "TESTING": True, "DEMO_MODE": True, "RATELIMIT_ENABLED": False,
        "JWT_SECRET_KEY": "test-only-secret-key-at-least-32-bytes",
        "SQLALCHEMY_DATABASE_URI": os.getenv("CERTICHAIN_TEST_DATABASE_URL") or f"sqlite:///{(tmp_path/'test.sqlite').as_posix()}",
    })
    with application.app_context():
        db.create_all()
    assert application.test_cli_runner().invoke(args=["seed-demo"]).exit_code == 0
    yield application
    with application.app_context():
        db.drop_all()

def login(app, role):
    client = app.test_client()
    response = client.post("/api/auth/login", json={"email":f"{role}@certichain.example","password":PASSWORD})
    assert response.status_code == 200, response.json
    return client

def write(client, path, data=None, method="POST"):
    csrf = client.get_cookie("csrf_access_token")
    return client.open("/api"+path, method=method, json=data, headers={"X-CSRF-TOKEN":csrf.value})

def test_registration_roles_logout(app):
    client = app.test_client()
    body = {"name":"New Recruiter","role":"hr","email":"new@example.com","password":"A unique password!"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409
    assert client.post("/api/auth/register", json={**body,"role":"super"}).status_code == 400
    assert client.post("/api/auth/login",json={"email":body["email"],"password":"wrong"}).status_code == 401
    assert client.post("/api/auth/login",json={"email":body["email"],"password":body["password"]}).status_code == 200
    assert client.get("/api/institutions").status_code == 403
    assert client.post("/api/auth/logout").status_code == 401
    assert write(client, "/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401

def test_password_reset_invalidates_session(app, caplog, monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    client = login(app, "hr")
    response = client.post("/api/auth/forgot",json={"email":"hr@certichain.example"})
    assert response.status_code == 200
    token = re.search(r"token=([A-Za-z0-9_-]+)",caplog.text)[1]
    body = {"token":token,"password":"Changed passport phrase!"}
    assert client.post("/api/auth/reset",json=body).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/reset",json=body).status_code == 400
    assert client.post("/api/auth/login",json={"email":"hr@certichain.example","password":body["password"]}).status_code == 200

def test_real_ethereum_pdf_qr_and_revocation(app, tmp_path):
    web3 = Web3(Web3.HTTPProvider(app.config["RPC_URL"], request_kwargs={"timeout":2}))
    artifact = ROOT/"blockchain/artifacts/contracts/CertiChain.sol/CertiChain.json"
    if not artifact.exists() or not web3.is_connected():
        pytest.fail("Compile the contract and start the local Hardhat node before this integration test.")
    code = json.loads(artifact.read_text())
    owner = web3.eth.accounts[0]
    issuer = Account.create()
    web3.eth.wait_for_transaction_receipt(web3.eth.send_transaction({"from":owner,"to":issuer.address,"value":10**18}))
    factory = web3.eth.contract(abi=code["abi"],bytecode=code["bytecode"])
    deployment = web3.eth.wait_for_transaction_receipt(factory.constructor(owner).transact({"from":owner}))
    contract = web3.eth.contract(address=deployment.contractAddress,abi=code["abi"])
    config = dict(address=contract.address,abi=code["abi"],chainId=web3.eth.chain_id,
                  deploymentTx=Web3.to_hex(deployment.transactionHash),block=deployment.blockNumber)
    path = tmp_path/"chain.json"
    path.write_text(json.dumps(config))
    app.config["DEPLOYMENT"] = path
    admin, college, student, recruiter = (login(app, role) for role in ("super","college","student","hr"))
    assert write(college,"/students",{}).status_code == 403
    institution = admin.get("/api/institutions").json[0]
    message = write(college,"/wallet/challenge",{"wallet":issuer.address}).json["message"]
    assert write(college,"/wallet/confirm",{"signature":"0x"+"00"*65}).status_code == 400
    signature = issuer.sign_message(encode_defunct(text=message)).signature
    assert write(college,"/wallet/confirm",{"signature":Web3.to_hex(signature)}).status_code == 200
    tx = contract.functions.authorizeIssuer(issuer.address).transact({"from":owner})
    web3.eth.wait_for_transaction_receipt(tx)
    approved = write(admin,f'/institutions/{institution["id"]}',{"action":"authorize","tx":Web3.to_hex(tx)})
    assert approved.status_code == 200, approved.json
    assert write(college,"/students",{"name":"Fictional Learner","email":"learner@example.com","password":PASSWORD,"roll":"SEC-1"}).status_code == 201
    assert len(college.get("/api/students").json) == 2
    data = {"roll":"DEMO-001","course":"Bachelor of Science","branch":"Information Systems","cgpa":"9.20","year":"2026"}
    csv = b"roll,course,branch,cgpa,year\nDEMO-001,Demo Course,Demo Branch,9.20,2026\nDEMO-001,Demo Award,Demo Branch,9.20,2026\n"
    bulk = college.post("/api/certificates/bulk", data={"file":(BytesIO(csv),"students.csv")},
                        headers={"X-CSRF-TOKEN":college.get_cookie("csrf_access_token").value})
    assert bulk.status_code == 201 and len(bulk.json) == 2
    response = write(college,"/certificates",data)
    assert response.status_code == 201, response.json
    draft = response.json
    identifier = draft["id"]
    endpoint = "/certificates/"+identifier
    assert write(college, endpoint+"/sync").status_code == 409
    assert student.get("/api/certificates").json == []
    assert recruiter.get("/api"+endpoint+"/pdf").status_code == 403

    def sign(function):
        unsigned = function.build_transaction({"from":issuer.address, "nonce":web3.eth.get_transaction_count(issuer.address)})
        signed = issuer.sign_transaction(unsigned)
        receipt = web3.eth.wait_for_transaction_receipt(web3.eth.send_raw_transaction(signed.raw_transaction))
        assert receipt.status == 1

    assert len({item["id"] for item in bulk.json}) == 2
    for item in bulk.json:
        batch_id = item["id"]
        sign(contract.functions.issueCertificate(batch_id, item["digest"]))
        assert write(college, f"/certificates/{batch_id}/sync").json["status"] == "issued"
        lookup = recruiter.post("/api/verify", json={"id": batch_id})
        assert lookup.json["status"] == "record_active"
    assert {item["id"] for item in student.get("/api/certificates").json} == {
        item["id"] for item in bulk.json
    }

    sign(contract.functions.issueCertificate(identifier,draft["digest"]))
    assert write(college,endpoint+"/sync").status_code == 200
    assert write(college,endpoint+"/sync").status_code == 200
    pdf = student.get("/api"+endpoint+"/pdf").data
    assert pdf.startswith(b"%PDF-")
    assert student.get("/api"+endpoint+"/qr").data.startswith(b"\x89PNG")
    assert "student" not in recruiter.post("/api/verify",json={"id":identifier,"method":"qr"}).json
    assert recruiter.post("/api/verify",json={"id":identifier,"method":"qr"}).json["status"] == "record_active"

    def upload(content):
        return recruiter.post("/api/verify",data={"file":(BytesIO(content),"credential.pdf")})

    assert upload(pdf).json["status"] == "active"
    assert upload(pdf+b"\n% Modified demo").json["status"] == "mismatch"
    assert recruiter.post("/api/verify",json={"id":"0x"+"f"*64}).json["status"] == "missing"
    web3.eth.wait_for_transaction_receipt(contract.functions.removeIssuer(issuer.address).transact({"from":owner}))
    assert upload(pdf).json["status"] == "issuer"
    web3.eth.wait_for_transaction_receipt(contract.functions.authorizeIssuer(issuer.address).transact({"from":owner}))
    sign(contract.functions.revokeCertificate(identifier))
    assert write(college,endpoint+"/sync").status_code == 200
    assert upload(pdf).json["status"] == "revoked"
    assert admin.get("/api/analytics").json["revoked"] == 1
    app.config["DEPLOYMENT"] = tmp_path/"missing.json"
    assert upload(pdf).status_code == 503
    assert upload(pdf).json["status"] == "unavailable"
