# REST API

All paths are under `/api`. JSON mutations accept `Content-Type: application/json` unless noted. Sign-in sets an HttpOnly JWT cookie and a readable `csrf_access_token` cookie. Send its value in `X-CSRF-TOKEN` for authenticated mutations. A matching authorization role and institution or student scope are required for protected records.

| Method and path | Access | Input or response |
| --- | --- | --- |
| POST /auth/register | Public | name, email, password, role (college/hr), institution and university for college |
| POST /auth/login | Public | email, password; returns profile and session cookies |
| POST /auth/logout | Session | Revokes session and clears cookies |
| GET /auth/me | Session | Account profile and institution status |
| POST /auth/forgot | Public | email; requests a time-limited password reset |
| POST /auth/reset | Public | token, password |
| GET /chain | Session | chainId, address, ABI and deployment transaction |
| POST /wallet/challenge | College | wallet address; returns the message to sign |
| POST /wallet/confirm | College | signature from the challenged wallet |
| GET /institutions | Super | Institutions and their wallet and approval state |
| POST /institutions/:id | Super | action (authorize/suspend/reject), tx for on-chain actions |
| GET /students | Super/college | Scoped registered students |
| POST /students | Active college | name, email, roll, initial password |
| PATCH /students/:id | Active college | name, email, roll |
| GET /certificates | Super/college/student | Scoped credentials and confirmation metadata |
| POST /certificates | Active college | roll, course, branch, cgpa, year |
| POST /certificates/bulk | Active college | Multipart file field with CSV or XLSX |
| POST /certificates/:id/sync | Super/college | Reconcile issuance or revocation using contract events |
| GET /certificates/:id/pdf | Super/college/student | Original issued PDF as attachment |
| GET /certificates/:id/qr | Super/college/student | PNG verification QR code |
| POST /verify | Public | JSON id and method (id/qr), or multipart PDF file and optional id |
| GET /stats | Public | Issued credentials, approved institutions, verification requests |
| GET /analytics | Session | Role-scoped counts, chart data and recent transactions |
| GET /audit | Super | Recent audit events |

Public verification returns status, label, method and verifiedAt, plus public registry metadata when available. Status values are `active`, `record_active`, `mismatch`, `revoked`, `missing`, `issuer` and `unavailable`. Business outcomes normally return HTTP 200. Blockchain unavailability returns 503. Invalid inputs, authentication failures, duplicate records, upload limits and throttling return 4xx responses.
