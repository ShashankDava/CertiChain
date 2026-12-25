# CertiChain

![React and Vite](https://img.shields.io/badge/frontend-React%20%2B%20Vite-57DDF7)
![Python and Flask](https://img.shields.io/badge/backend-Python%203.12%20%2B%20Flask-A695FF)
![Ethereum and Solidity](https://img.shields.io/badge/registry-Ethereum%20%2B%20Solidity-627EEA)
![SQLite and MySQL](https://img.shields.io/badge/storage-SQLite%20%2F%20MySQL-7388A6)

CertiChain is an academic credential registry. Institutions issue PDF certificates and anchor their SHA-256 fingerprints to Ethereum. Students retrieve their credentials, and employers can check a registry record by ID or QR code or verify the exact PDF bytes.

## Features

| Workspace | Capabilities |
| --- | --- |
| Super administrator | Authorize institution wallets, suspend issuers, review credentials and inspect audit logs |
| Institution administrator | Prove wallet ownership, manage students, issue individual certificates, prepare CSV or XLSX batches, reconcile transactions and revoke credentials |
| Student | View issued credentials, download PDFs and share verification links |
| Employer / recruiter | Open public verification by certificate ID, QR code or uploaded PDF |

PDF verification compares the uploaded bytes with the anchored fingerprint. An ID or QR lookup checks the registry record and its current status. Student records and generated PDFs live in the application database. Ethereum stores the opaque ID, digest, issuer address, issuance timestamp and revocation state.

## Architecture

```mermaid
flowchart LR
  Browser["React + Vite workspace"] -->|HTTP / JSON| API["Flask API"]
  Browser -->|Message and transaction signing| Wallet["MetaMask"]
  API -->|Students, PDFs, accounts, audit| DB[("SQLite / MySQL")]
  API -->|RPC reads and event reconciliation| Chain["CertiChain Solidity registry"]
  Wallet -->|Signed Ethereum transaction| Chain
```

```mermaid
sequenceDiagram
  participant I as Institution
  participant A as Flask
  participant E as Ethereum
  participant V as Public verifier
  I->>A: Prepare credential
  A-->>I: Opaque ID and PDF digest
  I->>E: Sign and submit issuance
  I->>A: Sync mined transaction
  A->>E: Check record and issuance event
  V->>A: Submit PDF, certificate ID or QR
  A->>E: Read certificate and issuer status
  A-->>V: Return verification outcome
```

## Screenshots

Captured from the built React app in Chrome with fictional fixture data. The previews show the interface and its role-specific views.

![CertiChain landing page with a floating digital certificate](documentation/screenshots/landing.png)

| Workspace | Preview |
| --- | --- |
| Super administrator | [Registry overview](documentation/screenshots/super-dashboard.png) |
| Institution administrator | [Issuance workspace](documentation/screenshots/college-dashboard.png) |
| Student | [Student workspace](documentation/screenshots/student-dashboard.png) |
| Employer / recruiter | [Employer workspace](documentation/screenshots/hr-dashboard.png) |
| Public verifier | [Certificate verification](documentation/screenshots/verification.png) |

## Local installation on Windows

Use Windows PowerShell with Node.js 22 LTS, npm, Python 3.12 and the Python Launcher. MetaMask is needed for manual browser signing. The local demo uses SQLite and a loopback Ethereum development node.

```powershell
.\setup.bat
.\start.bat
```

Open [CertiChain on localhost](http://127.0.0.1:5173). Setup installs dependencies, generates a local JWT secret, compiles the contract, migrates the database and seeds demo accounts. Startup brings up Ethereum JSON-RPC, Flask and Vite. Run `.stop.bat` to stop the services.

### Windows with Ubuntu WSL

Use this path if native Windows denies npm workspace links or blocks a Python extension. Use Node.js 22 and Python 3.12 with virtual environment support installed **inside Ubuntu**. Copy the clean project into the Linux filesystem under your WSL home directory before installing.

Run setup from the project root in Ubuntu.

```bash
bash scripts/setup-wsl.sh
```

Open three Ubuntu terminals in that directory. Start the chain in the first.

```bash
npm run node:persistent -w blockchain
```

Once the chain is listening, deploy the contract and start Flask in the second terminal.

```bash
npm run deploy -w blockchain
.venv/bin/python -m flask --app backend/app.py run --host 127.0.0.1
```

Start Vite in the third terminal.

```bash
npm run dev -w frontend
```

Open [CertiChain on localhost](http://127.0.0.1:5173). Press Ctrl+C in each terminal to stop its service. On Ubuntu, use `.venv/bin/python` for the test and demo commands below.

### Fictional demo accounts

With `DEMO_MODE=1`, these accounts use the same local demo password, `DemoCertiChain!2026`.

| Email | Role |
| --- | --- |
| `super@certichain.example` | Super administrator |
| `college@certichain.example` | Northstar Institute administrator |
| `student@certichain.example` | Avery Rowan, student |
| `hr@certichain.example` | Employer / recruiter |

The [local setup guide](documentation/LOCAL-SETUP.md) covers MetaMask, MySQL, chain persistence and troubleshooting. The [sample CSV](sample-data/students.csv) prepares two credentials. The [scripted demo](scripts/run_demo.py) issues and verifies both CSV records and generates original, edited and revoked PDF fixtures against the running local chain. The [API reference](documentation/API.md) and [project notes](documentation/PROJECT.md) describe the service and schema.

## Test results

A fresh Ubuntu WSL2 copy passed setup with Node.js 22.16.0, npm 10.9.2 and Python 3.12.16. Setup installed dependencies, compiled the contract, migrated an empty SQLite database and seeded fictional accounts. The test run deployed the contract to a fresh local Ethereum chain.

| Check | Observed result |
| --- | --- |
| Build and automated suites | Vite build passed, Hardhat **1 passed**, pytest **3 passed** |
| Bulk issuance | Both CSV rows became distinct signed and mined credentials. Flask synced both records, public lookups returned active, and both appeared in the student account. |
| Original and modified PDFs | The original returned `active`. A byte-altered copy returned `mismatch`. |
| QR verification | A generated QR PNG decoded to its verification URL. The URL opened and its certificate lookup returned `record_active`. |
| Revocation and restart | A mined revocation made the original PDF return `revoked`. Restart preserved the deployment, receipts, original PDF bytes and verification outcomes. |

A separate fresh native Windows copy passed `npm ci` and the Vite build. Windows Application Control blocked a native Python dependency on the test machine. The full backend and certificate workflows above ran in WSL2 with local development wallets.

### Reproduce the tests

```powershell
npm.cmd test -w blockchain
.\.venv\Scripts\python.exe -m pytest tests -q
npm.cmd run build -w frontend
.\.venv\Scripts\python.exe scripts\run_demo.py
```

Run the tests after setup and startup. The Flask integration test deploys a separate contract and uses a temporary SQLite database by default. The [verification report](documentation/TESTING.md) records the test scope, restore check and native Windows results.
