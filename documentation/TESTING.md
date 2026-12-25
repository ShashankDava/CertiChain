# Portfolio verification

The full run started with an empty Ubuntu WSL2 project directory. It used Node.js 22.16.0, npm 10.9.2, Python 3.12.16, a fresh SQLite database and a new loopback Ganache chain. The production frontend build and the live Vite-to-Flask flow were exercised separately.

| Check | Result |
| --- | --- |
| Clean setup | Passed. `bash scripts/setup-wsl.sh` installed Python and npm dependencies, generated local configuration, compiled six Solidity files, applied the initial database migration and seeded four fictional accounts. |
| Frontend production build | Passed in the WSL2 and native Windows clean copies. |
| Solidity contract suite | **1 passed.** Verified deployment, issuer authorization and suspension, duplicate ID rejection and revocation. |
| Flask integration suite | **3 passed.** Covered login and session behavior, password reset, access control, wallet proof, real signed transactions, CSV bulk issuance, reconciliation, certificate verification and revocation. |
| Bulk issuance through the live app | **Passed.** Uploaded the two-row sample CSV over the Vite proxy. Each draft had a unique ID, was mined and reconciled, returned `record_active` through public lookup and appeared in the authorized student session. |
| PDF verification through the live app | **Passed.** Downloaded an original PDF and verified it as `active`. An altered copy returned `mismatch`. |
| QR verification through the live app | **Passed.** Independently decoded the generated PNG with ZXing-C++ 3.2.2 in the test directory, opened the URL carried by the QR code and verified the decoded ID as `record_active` through the running app. |
| Revocation and restart | **Passed.** A mined transaction changed the PDF outcome to `revoked`. After restarting Ethereum, Flask and Vite, the deployment and receipts matched, original PDFs were byte-identical, and active, modified, revoked and missing lookups returned the expected outcomes. |

## Windows installation findings

The fresh native Windows run installed 708 npm packages from the local cache and built the frontend. On this machine, Windows Application Control blocked the `bitarray` native extension used by Web3.py. The full run used Linux wheels inside Ubuntu WSL2. The Windows policy was unchanged.

The first WSL install exposed a macOS-only `fsevents` entry under Ganache that npm treated as mandatory. The lockfile now marks that entry optional, and an unmodified `npm ci` command passed in the next fresh WSL directory. That install reported 47 advisory findings in the development dependency tree, including 6 critical and 22 high findings.

## Reproduce on Ubuntu WSL

Start the services as described in the [README](../README.md#windows-with-ubuntu-wsl), then run the checks from another Ubuntu terminal in the project directory.

```bash
npm test -w blockchain
.venv/bin/python -m pytest tests -q
npm run build -w frontend
.venv/bin/python scripts/run_demo.py
```

The scripted demo uses unlocked local development wallets. After it finishes, stop and restart the three services and run the persistence check.

```bash
.venv/bin/python scripts/check_demo_restart.py
```

The automated flow exercised the application API, Vite proxy and real local Ethereum transactions. MetaMask confirmation dialogs, browser camera capture, live SMTP and MySQL were outside this run. The README screenshots use fictional fixture responses.

## Public package review

The supplied project directory is outside a Git working tree. The supplied ZIP listing contained no Git metadata, private `.env` file, SQLite file, key file or log. There was no Git history available in these sources to audit. The public copy excludes dependencies, generated PDFs, local configuration, blockchain state and logs. The included account credentials belong to the fictional local demo.
