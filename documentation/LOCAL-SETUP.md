# CertiChain

CertiChain is a digital certificate registry for institutions, students, and employers. An institution prepares a PDF and signs a transaction from its authorized Ethereum wallet. Employers can check the registry by certificate ID or QR code and can upload the original PDF to verify its SHA-256 hash.

Native PowerShell setup is documented below. If your Windows policy blocks a native Python dependency, use the [Ubuntu WSL setup](../README.md#windows-with-ubuntu-wsl).

## What you need on Windows

- Windows 11 and VS Code
- Node.js 22 LTS with npm
- Python 3.12 with the Windows launcher (`py`)
- MetaMask in a desktop browser for the manual signing workflow
- MySQL 8.4 LTS if you want MySQL storage. The default local demo uses SQLite.

Open the project folder in VS Code. Choose **Terminal → New Terminal** and run these commands from the project root.

```powershell
.\setup.bat
.\start.bat
```

Open [CertiChain](http://127.0.0.1:5173). Run `.\stop.bat` to stop the project services. The terminal commands install dependencies and create a virtual environment, generate a local JWT secret, compile Solidity, run database migrations, start the persistent Ganache Ethereum node, deploy or reopen the contract, and start Flask and Vite. Service logs are in `.runtime`.

### MySQL setup

1. Install and start MySQL Server, then connect in MySQL Workbench or the MySQL command-line client.
2. Run [database/setup.sql](../database/setup.sql). Create a dedicated MySQL user and grant it privileges on the `certichain` database. A local installation can grant `ALL PRIVILEGES ON certichain.*` to that user to allow both migrations and app operations.
3. Copy `.env.example` to `.env` and set `DATABASE_URL=mysql+pymysql://certichain_user:YOUR_ENCODED_PASSWORD@127.0.0.1:3306/certichain?charset=utf8mb4`. Percent-encode reserved URL characters in the password.
4. Set `JWT_SECRET_KEY` to a random value of at least 32 characters. You can generate one with `py -3.12 -c "import secrets; print(secrets.token_urlsafe(48))"`.
5. Run setup and start again. The Flask migration command applies the checked-in schema to the configured database.

### Development-only accounts

All four accounts use the password `DemoCertiChain!2026` when `DEMO_MODE=1`.

| Email | Role |
| --- | --- |
| `super@certichain.example` | Super administrator |
| `college@certichain.example` | Northstar Institute administrator |
| `student@certichain.example` | Avery Rowan, student |
| `hr@certichain.example` | Employer / recruiter |

New college and recruiter accounts can register from the website. A college provisions its own students with an initial password. A super administrator can be provisioned from the CLI with `.\.venv\Scripts\python.exe -m flask --app backend/app.py create-admin`.

### MetaMask and the full workflow

In MetaMask, add a custom network named **CertiChain Local**, with RPC URL `http://127.0.0.1:8545`, chain ID `31337`, and currency symbol `ETH`. Use a separate local development wallet profile. The development node prints its deterministic test accounts and keys to `.runtime/chain.log`. Import accounts #0 and #1 only into the development profile. Account #0 owns the registry. Account #1 is the fictional institution issuer. These accounts are exclusively for local test ETH.

1. Sign in as the college. In **Wallet**, select account #1 and **Connect and prove ownership**. Approve the message signature.
2. Sign in as the super administrator. Open **Institutions**, select #0 in MetaMask, and authorize Northstar Institute. Confirm the transaction.
3. Sign in as the college again and switch to #1. In **Students**, register a student. **Issue certificates** prepares an original PDF and prompts you to sign its SHA-256 digest. Use roll `DEMO-001` for the seeded student.
4. If you cancel signing or the browser closes, find the draft in **Certificates**. Use **Sign** if it is still unmined or **Sync** if it was mined. Institution actions also have a transaction reconciliation form.
5. Sign in as the recipient to download the PDF, view its QR code, and copy its verification link.
6. As a recruiter or public visitor, upload the original PDF, then a copy with a changed byte. Scan the QR or enter the ID to look up registry status. A changed upload with stripped metadata can be checked by supplying the certificate ID.
7. As the college using #1, revoke the certificate, then verify it again.

You can also run the scripted demo while all three services are up.

```powershell
.\.venv\Scripts\python.exe scripts\run_demo.py
```

This signs transactions with unlocked **local Ethereum accounts**, exercises Flask through Vite’s proxy, and writes three PDF fixtures to `sample-data`. Upload the fixtures on the same running chain. Fixtures belong to the deployment that created them and remain valid after a normal restart.

Upload [students.csv](../sample-data/students.csv) under **Bulk certificate issuance** to prepare two separate credentials for the seeded student. Supported formats are CSV and XLSX with the header `roll,course,branch,cgpa,year`.

### Local chain and restart behavior

The Windows scripts use a persistent, loopback-only Ganache node because Windows Application Control can block the native engine in current Hardhat releases. Hardhat still compiles, deploys and tests the Solidity contract against the local Ethereum JSON-RPC server. Ganache is an archived dependency included for local development compatibility. [Ganache release history](https://github.com/ConsenSys-archive/ganache/releases)

Stop and start normally. Keep these three components together across backups and restores.

- `.runtime/ethereum`, the persisted Ethereum state
- `backend/deployment.json`, the deployed contract identity and ABI
- The configured SQL database, which is `backend/certichain.sqlite` in the default demo

Startup checks the deployment transaction, block hash, and contract bytecode before serving the app. To check the fixture hashes and revocation after a restart, run the demo, stop the project, start it again, then run the restart check.

```powershell
.\.venv\Scripts\python.exe scripts\run_demo.py
.\stop.bat
.\start.bat
.\.venv\Scripts\python.exe scripts\check_demo_restart.py
```

To restore an existing registry, stop the services and restore matching backups of all three components. Use a new project directory and a fresh demo database if you deliberately want a separate registry. For continuing deployments, use a persistent Ethereum node operated for that environment.

### Troubleshooting on Windows

Run `.\start.bat` from the project folder. Wait for **CertiChain is ready** before opening the link. The script checks all three loopback ports and checks the Vite-to-Flask proxy. Open [Vite](http://127.0.0.1:5173/) and [Flask API stats](http://127.0.0.1:5000/api/stats) to isolate a connection failure. Keep the host spelling `127.0.0.1` consistent with MetaMask and the QR URLs.

If startup fails, read `.runtime/chain.error.log`, `.runtime/backend.error.log`, and `.runtime/frontend.error.log`. Close or stop only the process you recognize if a port is already occupied. A VS Code terminal runs on the Windows host and is the recommended place to start the trio.

If npm reports EPERM while linking workspaces, check whether the Windows environment permits npm workspace symlink creation. If Application Control blocks a Python wheel, use a Windows development environment approved to load that dependency.

When a Python venv launcher is restricted but a working Python 3.12 executable is installed, set `CERTICHAIN_PYTHON` to its full path before running setup. Setup can install libraries into a project-local folder and record the working interpreter in `.runtime/python-launcher.json`. In that mode, load the interpreter and its library path in your terminal before running Python commands.

```powershell
$root = (Get-Location).Path
. .\scripts\python-runtime.ps1
$certiPython = Get-CertiPython
& $certiPython -m pytest tests -q
```

### Run commands individually

```powershell
npm run node:persistent -w blockchain
```

Open three more terminals for deployment and the web services.

```powershell
npm run deploy -w blockchain
.\.venv\Scripts\python.exe -m flask --app backend/app.py run --host 127.0.0.1
npm run dev -w frontend
```

For a single-origin built app, run `npm run build -w frontend` and open [the Flask site](http://127.0.0.1:5000). Set `FRONTEND_URL=http://127.0.0.1:5000` before generating certificates in that setup.

### Tests

```powershell
npm test -w blockchain
.\.venv\Scripts\python.exe -m pytest tests -q
npm run build -w frontend
```

Start the persistent Ethereum node first for the Python integration tests. They deploy a separate contract and use a temporary SQLite database. To exercise a MySQL server, set `CERTICHAIN_TEST_DATABASE_URL` to a **dedicated empty disposable schema**. The test fixture creates and drops its tables.

For service configuration, schema, API, diagrams, and project presentation material, see [Project documentation](PROJECT.md) and [API reference](API.md).

