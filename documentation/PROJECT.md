# CertiChain project documentation

## Abstract

CertiChain issues academic credentials through a Flask application and anchors a SHA-256 digest of each original PDF in an Ethereum registry. A public verifier retrieves the chain record and checks its issuer and revocation state. A submitted PDF adds byte-level integrity verification. Institution and student data stay in the application database.

## Problem and objectives

Manual credential checks can require emails between employers and institutions. PDF files can be altered or forwarded independently of institution records. CertiChain gives vetted institutions a controlled issuance process, students access to their original credentials, and employers a public verification endpoint with limited disclosure.

Institutions commonly rely on stamped paper, digitally distributed PDFs, or internal portals. This project adds an independently queryable contract and an institutional wallet authorization process.

## System architecture

```mermaid
flowchart LR
    Browser[React browser app] -->|Same-origin JSON and files| Flask[Flask REST API]
    Browser -->|Sign message and transactions| Wallet[MetaMask]
    Wallet -->|JSON-RPC| Chain[Persistent local Ethereum registry]
    Flask -->|Read contract and verify receipts| Chain
    Flask -->|SQLAlchemy| Database[(MySQL or demo SQLite)]
    Flask -->|ReportLab and QRCode| PDF[Original certificate PDF]
    PDF --> Database
```

## Data flow

```mermaid
flowchart TD
    Draft[Approved college selects student and academic details] --> ID[Assign opaque certificate ID]
    ID --> QR[Encode verification URL in QR]
    QR --> PDF[Render and store exact PDF bytes]
    PDF --> Digest[Compute SHA-256]
    Digest --> Sign[College signs issuance transaction]
    Sign --> Confirm[API matches on-chain issuer, digest and event]
    Confirm --> Student[Student downloads saved bytes]
    Student --> Verify[Employer submits PDF or opens verification link]
    Verify --> Registry[API reads live registry and checks status]
    Registry --> Result[Public result with issuer and status]
```

## Use cases

```mermaid
flowchart LR
    SA[Super administrator] --> Manage((Authorize or suspend institutions))
    SA --> Audit((Review audit and transaction records))
    College[College administrator] --> Sign((Prove wallet ownership))
    College --> Enroll((Manage students))
    College --> Issue((Issue and revoke credentials))
    Learner[Student] --> Access((Download and share credentials))
    Employer[Recruiter or visitor] --> Verify((Check record or document))
```

## Data model

```mermaid
erDiagram
    INSTITUTION ||--o{ USER : associates
    INSTITUTION ||--o{ STUDENT : enrolls
    USER ||--o| STUDENT : owns_profile
    USER ||--o{ AUDIT_LOG : acts
    USER ||--o{ PASSWORD_RESET : requests
    USER ||--o| WALLET_CHALLENGE : proves
    STUDENT ||--o{ CERTIFICATE : receives
    INSTITUTION ||--o{ CERTIFICATE : issues
    INSTITUTION ||--o{ TRANSACTION : records
    CERTIFICATE ||--o{ TRANSACTION : anchors
    CERTIFICATE ||--o{ VERIFICATION_LOG : checks
    CERTIFICATE ||--o| REVOCATION_LOG : revokes
    TRANSACTION ||--o| REVOCATION_LOG : confirms
```

| Table | Key and contents |
| --- | --- |
| Institution | Integer ID, names, approval status and unique wallet |
| User | Integer ID, unique email, role, password hash, optional institution and token version |
| Student | Integer ID, unique user FK and roll unique per institution |
| Certificate | 32-byte hex ID, student and institution FKs, academic metadata, original PDF, unique digest, issue and revocation hashes |
| Transaction | Blockchain transaction hash, institution, optional certificate, action and recorded time |
| Verification log | Integer ID, optional certificate, method, outcome and timestamp |
| Revocation log | Certificate FK as primary key, revocation transaction and timestamp |
| Audit log | Integer ID, actor FK, action, target and timestamp |
| Session revocation | JWT ID and expiry |
| Wallet challenge | User FK, signed message and expiry |
| Password reset | Token digest, user FK and expiry |

The [initial migration](../database/migrations/versions/5ee95bc2f710_initial_certificate_registry.py) defines the exact SQLAlchemy column types and constraints.

## Contract and consistency

The contract uses OpenZeppelin AccessControl. The deployment owner can grant or remove issuer privileges. Each issuer can issue unique nonzero IDs and revoke its own records while authorized. The contract administrator can also revoke. Revocation is final. Suspension removes the issuer’s role and flags previously issued unrevoked records as **Unrecognized Issuer**. Reinstatement restores their active issuer status.

Flask stores a pending draft and the original PDF before MetaMask opens. Sync matches the on-chain digest and issuer with the draft and obtains the transaction hash from the contract event. Sync can be retried after transaction confirmation. ID and QR checks establish registry status, while PDF uploads additionally compare the exact document digest. Contract storage contains the opaque ID, digest, wallet, timestamp, and revocation flag.

## Security and operations

Flask uses scrypt password hashes, cookie-based JWTs with double-submit CSRF, persistent logout revocations, server-side role checks and scoped queries. Password reset tokens are stored as digests, expire after 20 minutes, and invalidate existing sessions when redeemed. Configure the SMTP settings for emailed resets. With no SMTP configured, demo links appear in the backend log. Production mode requires HTTPS, `COOKIE_SECURE=1`, `DEMO_MODE=0`, guarded database access, and a shared rate-limiter storage backend for multiple Flask workers. The Flask development server and unlocked Ganache wallets are for the local workflow.

The API limits upload sizes, omits personal information from public verification responses, and keeps original downloads owner-scoped. Institutions still need policies for authorization, grading accuracy, retention, and corrections. Ethereum supplies integrity and issuer status for the registered record. The employer and institution remain responsible for judging the credential and its underlying claims.

## Advantages and limitations

| Advantages | Limitations |
| --- | --- |
| Exact-byte integrity checking and live revocation | PDF re-exports and accessibility edits can change the digest |
| Public lookup with limited metadata | Valid copied IDs and QR codes can appear on altered documents |
| Recoverable pending drafts and audit history | An administrator must reconcile mined actions if a browser closes before sync |
| Institution-signed chain writes | Local chain storage, deployment metadata, and the application database must be backed up together |
| PDF and academic records in database backups | Lost original bytes cannot be recovered from a SHA-256 digest |

Future work can include production chain deployments, background event indexing, signed downloadable verification receipts, multi-signature registry administration, and institution SSO.

## Resume description

Built a React, Flask, and Ethereum academic credential platform with role-based workspaces, MetaMask-signed issuance, SHA-256 PDF verification, QR lookup, scoped student downloads, and on-chain revocation.

## Interview questions

**Why generate the QR code first?** It changes the PDF bytes. Its URL references a random credential ID, so the complete document can be hashed once without a dependency on its own digest.

**What happens if the blockchain is temporarily unreachable?** Existing records return an unavailable outcome, and drafts can be synced after connectivity returns.

**What stops an employer from seeing a student email?** Public responses omit the student profile and original PDF. Protected routes check account role and ownership before returning private records.

**How does suspension differ from revocation?** Suspension affects current authorization and can be reversed. Revocation applies to a specific certificate and is permanent in the contract.

**How is partial failure handled?** Pending metadata and bytes are saved first. A mined event reconciles the draft idempotently when the application regains connectivity.

See the [testing report](TESTING.md) for verification results and remaining coverage.
