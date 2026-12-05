# NetFlow architecture — modular monolith
One backend container, independent Python modules. React/Vite (Kimia) talks REST JSON to FastAPI (Sanaya), which calls William's pure finance engine and Dev's Solana adapter. SQLite records immutable plans, consent and transfer journal; no real funds. Optional n8n/ElevenLabs only after MVP.
```mermaid
flowchart TD
 U[Business user] --> F[React dashboard - Kimia]
 F <-->|REST JSON /api| B[FastAPI - Sanaya]
 subgraph Backend container
 B <--> N[Python netting and verification - William]
 B <--> D[(SQLite persistent volume)]
 B <--> S[Solana adapter - Dev]
 end
 S <-->|RPC and confirmations| C[Solana devnet / SPL token accounts]
 K[Local authorized demo wallet keys] --> S
 B <-.-> W[n8n optional]
 B <-.-> E[ElevenLabs read-only optional]
```
## Sequence
```mermaid
sequenceDiagram
 participant F as React
 participant B as FastAPI
 participant N as Finance
 participant D as SQLite
 participant S as Solana adapter
 participant C as Devnet
 F->>B: POST /plans (invoices)
 B->>N: Validate and calculate
 N-->>B: Balances, transfers, metrics
 B->>D: Persist immutable proposal
 B-->>F: Plan
 F->>B: POST approve (all demo participants consent)
 B->>D: Record consent
 F->>B: POST settle (idempotency key)
 B->>S: Verified approved transfers
 S->>D: Persist signed transaction signature before broadcast via backend journal
 S->>C: Submit authorized token transfer
 C-->>S: Confirmation or error/unknown
 S-->>B: Actual signature and status
 B->>D: Update journal
 B-->>F: Confirmed/partial/failed/unknown
```
## Proposed relational schema (simplify as needed)
```mermaid
erDiagram
 PARTICIPANT ||--o{ INVOICE : debtor
 PARTICIPANT ||--o{ INVOICE : creditor
 PLAN ||--o{ PLAN_INVOICE : contains
 INVOICE ||--o{ PLAN_INVOICE : included
 PLAN ||--o{ APPROVAL : records
 PARTICIPANT ||--o{ APPROVAL : consents
 PLAN ||--o{ TRANSFER : proposes
 TRANSFER ||--o{ TX_RECORD : journals
```
Participants (id,name,public wallet address); invoices (id,debtor_id,creditor_id,amount_minor); plan (id,status,metrics,immutable payload); approval (plan_id,participant_id,time); transfer (id,plan_id,debtor_id,creditor_id,amount_minor,status); tx record (transfer_id,signature,status). Simple persisted JSON plan plus journal is acceptable for MVP if state transitions and idempotency are protected.
## Deployment
```mermaid
flowchart LR
 subgraph Local Docker Compose
 F[frontend 5173] --> B[backend 8000]
 B --> D[(backend_data SQLite)]
 K[secrets read-only mount] --> B
 W[n8n 5678 optional] -.-> B
 end
 B --> R[Solana devnet RPC]
 E[ElevenLabs optional] -.-> B
```
Browser uses /api via Vite; internal backend:8000, n8n:5678. SQLite /storage/netflow.sqlite3. All services bound to loopback. Each developer's local database is independent. No LLM in authoritative calculations or signing. Existing SPL transfer instructions if official rules permit. No mainnet; multi-transfer settlement may be partial, not necessarily atomic. Do not resend unknown broadcasts.
## Ownership and files
Kimia frontend/src/components, pages, lib; Sanaya backend/app/api, models, services, database.py; William backend/app/finance (balances.py, netting.py, metrics.py proposed) and backend/tests/fixtures; Dev backend/app/integrations/solana and optional integrations. Everyone tests and merges via develop. See API.md, TEAM.md and issue #1. Architecture is target design, not implemented status.
