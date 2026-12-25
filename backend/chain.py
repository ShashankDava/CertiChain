import json
from pathlib import Path
from flask import current_app
from web3 import Web3

class ChainUnavailable(Exception):
    pass

def connected():
    try:
        config = json.loads(Path(current_app.config["DEPLOYMENT"]).read_text())
        web3 = Web3(Web3.HTTPProvider(current_app.config["RPC_URL"], request_kwargs={"timeout": 4}))
        if web3.eth.chain_id != config["chainId"]:
            raise ChainUnavailable()
        receipt = web3.eth.get_transaction_receipt(config["deploymentTx"])
        if (receipt.contractAddress != config["address"]
                or (config.get("blockHash") and Web3.to_hex(receipt.blockHash) != config["blockHash"])
                or not web3.eth.get_code(config["address"])):
            raise ChainUnavailable()
        return config, web3, web3.eth.contract(address=config["address"], abi=config["abi"])
    except Exception as error:
        raise ChainUnavailable() from error

def record(contract, identifier):
    try:
        return contract.functions.verifyCertificate(identifier).call()
    except Exception as error:
        raise ChainUnavailable() from error

def events(contract, config, name, identifier):
    try:
        return getattr(contract.events, name)().get_logs(
            from_block=config["block"], to_block="latest", argument_filters={"id": identifier})
    except Exception as error:
        raise ChainUnavailable() from error
