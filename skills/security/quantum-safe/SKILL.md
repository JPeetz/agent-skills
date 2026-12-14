---
name: quantum-safe
description: >-
  Use this skill when migrating an application, service, or fleet to post-quantum
  cryptography — inventorying RSA/ECDSA/ECDH/X25519/Ed25519/DH/DSA use across code,
  dependencies, TLS/SSH configuration, JWTs, signatures, and data at rest; moving key
  exchange to hybrid ML-KEM (FIPS 203), signatures to ML-DSA or SLH-DSA (FIPS 204/205),
  symmetric crypto to AES-256/ChaCha20; and consolidating it all behind one crypto-agile
  module. Produces a prioritized inventory, a migration plan with rollback, drop-in
  crypto abstraction, hybrid TLS/SSH configs, verification evidence, and a
  compliance-mapped report (NSA PP-26-4956, CNSA 2.0, NIST IR 8547).
version: 1.0.0
author: Skill Foundry
license: MIT
platforms:
  - linux
  - macos
  - windows
  - ci
compatibility:
  agents:
    - claude-code
    - codex
    - cursor
    - openclaw
    - gemini-cli
    - github-copilot
    - hermes
  requires:
    - python3 (>= 3.9) for scripts/pqc_scan.py
    - openssl (>= 3.5) for hybrid TLS/SSH verification commands
  optional:
    - liboqs / oqs-provider
    - BoringSSL or AWS-LC (ML-KEM/ML-DSA capable)
    - go (>= 1.24), rust (>= 1.85), node (>= 22)
tags:
  - post-quantum
  - pqc
  - cryptography
  - ml-kem
  - ml-dsa
  - slh-dsa
  - fips-203
  - fips-204
  - fips-205
  - crypto-agility
  - tls
  - ssh
  - jwt
  - key-exchange
  - data-at-rest
  - cnsa-2.0
  - nist-ir-8547
  - migration
  - compliance
---

# Quantum-Safe (Post-Quantum Cryptography Migration)

## Overview

Move a real codebase from RSA/ECDSA/ECDH/X25519/Ed25519/DH/DSA to post-quantum and
hybrid cryptography without breaking the running application. The deliverable is not
"add a library" — it is a **crypto-agile boundary**: one module that owns every key
exchange, signature, symmetric cipher, hash, and stored key, so the next algorithm
swap (or a broken parameter set) is a config change, not a rewrite.

This skill covers the full migration: inventory → plan → abstraction → key exchange →
data at rest → symmetric/hash cleanup → signatures and tokens → verification →
lock-in → report.

**Context (December 2026).** NIST has finalized FIPS 203 (ML-KEM), FIPS 204 (ML-DSA),
and FIPS 205 (SLH-DSA). NSA's CNSA 2.0 timeline and advisory PP-26-4956 require
national-security systems to be PQC-capable by 2030 and fully migrated by 2033;
NIST IR 8547 deprecates RSA/ECC by 2030 and disallows them by 2035. Hybrid schemes
(X25519MLKEM768, secp256r1MLKEM768, X25519+ML-DSA) are the RFC 10024 / IETF default
for the transition because they preserve classical security if the PQC primitive fails.

## When to Use

- A dependency, auditor, customer, or regulation requires a PQC roadmap or CBOM
- You must produce a cryptographic inventory (algorithms, key sizes, key locations, owners)
- You are upgrading TLS/SSH/IPsec to hybrid key exchange
- You own JWTs, code signing, package signing, or document signatures
- You are storing encrypted data with long confidentiality requirements (harvest-now,
  decrypt-later exposure)
- You are starting a new project and want PQC-ready defaults from day one
- You need to answer "are we quantum-safe?" with evidence, not assurances

Do **not** use this skill to design or implement a new cryptographic primitive. That is
never the job here.

## Non-Negotiable Rules

1. **Never implement cryptography.** No custom ciphers, KEMs, signature schemes, padding,
   KDFs, or "quantum-safe" math. Use FIPS-validated libraries (OpenSSL 3.5+, BoringSSL,
   AWS-LC, liboqs/oqs-provider, Go/Rust stdlib, `cryptography`, BouncyCastle). If a needed
   primitive is missing from the library, stop and report the gap.
2. **Never touch live secrets.** Do not read, print, copy, rotate, or generate production
   private keys, keystores, HSMs, or cloud KMS material. Work against config, code, and
   test fixtures. Rotation is a human-approved, out-of-band change order.
3. **Hybrid by default.** Every key exchange and (where supported) every signature goes
   hybrid during the transition — classical + PQC in one negotiation. Never ship PQC-only
   to a heterogeneous client population without a measured reason and a fallback path.
4. **Keep the application working.** Every migration step is independently deployable,
   observable, and reversible. No big-bang cutover. A failed negotiation must degrade to
   the classical path, not to an outage.
5. **Interoperate or flag it.** If a client, device, or third party cannot negotiate the
   PQC algorithm, record it as an explicit compatibility exception with an owner and a
   date — never silently downgrade.
6. **Measure, don't assert.** "Migrated" requires captured evidence: negotiated group,
   signature algorithm, key size, cipher suite, library version, test output. Claims
   without evidence are marked unverified.
7. **Never weaken anything to make the migration pass.** No TLS 1.0, no `MD5`/`SHA-1`
   fallback, no shorter keys, no disabled verification, no `InsecureSkipVerify`.

## Workflow

### Step 0 — Preflight

Establish scope and safety before touching code:

- Repo(s), services, languages, deploy targets, and whether anything is live.
- Which data has long confidentiality requirements (that determines urgency).
- Which standards apply: CNSA 2.0, NIST IR 8547, PCI DSS, HIPAA, FedRAMP, internal policy.
- Available tooling: OpenSSL version, language runtime version, whether liboqs/oqs-provider
  or a PQC-capable TLS stack is even present.
- A git branch and a clean baseline: record current test results so regressions are
  attributable.

If a production system is live and you have no staging environment or rollback path,
stop and report that as the blocking finding. Do not "migrate carefully in prod."

### Step 1 — Inventory

Find every cryptographic use before replacing any of it. Run the bundled scanner for a
first pass, then confirm by reading:

```bash
python3 <skill-dir>/scripts/pqc_scan.py <repo> --format json --out inventory.json
python3 <skill-dir>/scripts/pqc_scan.py <repo> --format text
```

The scanner is a heuristic skeleton — it finds call sites and config patterns; it does
not prove which algorithm is actually negotiated at runtime. Combine three sources:

| Source | What to collect |
|---|---|
| **Code** | library imports, `RSA`/`EC`/`ECDSA`/`Ed25519`/`X25519`/`DH`/`DSA` constructors, key sizes, `crypto/*`, `java.security`, `System.Security.Cryptography`, `openssl` bindings |
| **Dependencies** | `openssl`, `cryptography`, `pycryptodome`, `bouncycastle`, `node-forge`, `jsonwebtoken`, `jose`, `ring`, `rustls`, `golang.org/x/crypto`, `paramiko`, `cryptography.io` versions — and whether the version even supports ML-KEM/ML-DSA |
| **Configuration / runtime** | nginx/Apache/Envoy `ssl_ciphers`/`ssl_ecdh_curve`, sshd `KexAlgorithms`/`HostKeyAlgorithms`, JWT `alg`, keystore/truststore contents, cloud KMS key specs, S3/DB encryption settings, code-signing config |
| **Data** | encrypted columns, files, backups, TDE, envelope-encryption wrappers, key-wrap keys |

Record per finding: **id, file:line, purpose (KEX / signature / encryption / hashing /
token / storage), algorithm, key size, library + version, data lifetime, exposure
(internet/internal), owner, and whether it is reachable at runtime**. A finding you
cannot classify is still a finding — mark it `unknown` and list it.

Also produce a **Cryptographic Bill of Materials (CBOM)** export — CycloneDX 1.6 supports
`cryptoProperties`; if unavailable, a structured JSON/CSV with the same fields is
acceptable.

### Step 2 — Plan and Prioritize

Rank by **exposure × data lifetime × breakability**, not by file count:

1. **P0** — Internet-facing key exchange or signature on long-lived data
   (harvest-now-decrypt-later): TLS terminations, VPN/IPsec, SSH to public hosts,
   firmware/package signing, root CAs.
2. **P1** — Internal transport with long-lived secrets, service-to-service mTLS,
   database links, message brokers.
3. **P2** — Stored data with a multi-year confidentiality requirement.
4. **P3** — Short-lived tokens, session cookies, ephemeral signatures.
5. **P4** — Crypto that is already dead (unused imports, legacy endpoints).

Produce a migration plan with, per wave: change, blast radius, feature flag, rollback,
verification command, and owner. Config-only waves ship before code waves.

### Step 3 — Build the Crypto-Agile Module

Create **one** boundary that all application crypto goes through. Nothing outside it may
call a primitive directly. The module must expose intent, not algorithms:

```python
# crypto/agile.py — illustrative shape, not a drop-in implementation
from dataclasses import dataclass
from enum import Enum

class Purpose(str, Enum):
    KEY_EXCHANGE = "key_exchange"
    SIGN = "sign"
    ENCRYPT = "encrypt"
    HASH = "hash"

@dataclass(frozen=True)
class Policy:
    purpose: Purpose
    allow: tuple[str, ...]        # ordered: hybrid first, classical fallback
    min_key_bits: int
    forbid: tuple[str, ...] = ("rsa1024", "sha1", "md5", "3des", "ecb")

class CryptoProvider:
    """Backed by OpenSSL/BoringSSL/AWS-LC/liboqs — never hand-rolled."""

    def negotiate(self, purpose: Purpose, peer_supported: list[str]) -> str:
        policy = self.policy_for(purpose)
        for alg in policy.allow:              # hybrid first
            if alg in peer_supported:
                return alg
        raise CryptoUnavailable(purpose, peer_supported, policy.allow)

    def sign(self, key_id: str, data: bytes) -> bytes: ...
    def verify(self, key_id: str, data: bytes, sig: bytes) -> bool: ...
    def wrap(self, key_id: str, dek: bytes) -> bytes: ...
    def unwrap(self, key_id: str, wrapped: bytes) -> bytes: ...
```

Rules for the module:

- **Config-driven policy**, loaded from env/file, with a startup assertion that no
  forbidden algorithm is reachable.
- **Versioned ciphertext/key formats** (`v1:classical`, `v2:hybrid`, `v3:pqc`) so old data
  stays readable while new data is written with the strongest available scheme.
- **Negotiation, not hardcoding**, at every protocol boundary.
- **Telemetry**: emit the chosen algorithm per operation (metric/log) so the fleet's real
  posture is measurable.
- **One place to fail closed**: unknown algorithm or missing key → explicit error, never
  a silent fallback to a weak default.

### Step 4 — Key Exchange (TLS, SSH, VPN, mTLS)

Hybrid groups are the default. Preferred ordering:

| Use | Preferred | Fallback (transition only) |
|---|---|---|
| TLS 1.3 | `X25519MLKEM768` (RFC 10024 / IANA 0x11EC) | `X25519`, `secp256r1` |
| TLS 1.3 (CNSA 2.0) | `secp256r1MLKEM768`, `SecP384r1MLKEM1024` | — |
| SSH KEX | `mlkem768x25519-sha256`, `sntrup761x25519-sha512` | `curve25519-sha256` |
| IPsec/IKEv2 | ML-KEM hybrid per vendor (e.g. `mlkem768` proposal) | ECP-256 |
| mTLS | hybrid group + ML-DSA or hybrid cert chain | ECDSA P-256 |

Reference configurations (verify against your server version — names differ):

```nginx
# nginx >= 1.27 with OpenSSL 3.5 / oqs-provider
ssl_protocols TLSv1.3;
ssl_ecdh_curve X25519MLKEM768:X25519:secp256r1;
ssl_ciphers 'TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256';
```

```sshconfig
# sshd_config
KexAlgorithms mlkem768x25519-sha256,curve25519-sha256
HostKeyAlgorithms ssh-ed25519,ssh-mldsa-44   # only if the build supports ML-DSA host keys
```

```yaml
# Envoy / Istio
tls_params:
  tls_maximum_protocol_version: TLSv1_3
  ecdh_curves: [X25519MLKEM768, X25519, P-256]
```

Verification, per endpoint:

```bash
openssl s_client -connect host:443 -groups X25519MLKEM768 -tls1_3 </dev/null 2>/dev/null \
  | grep -E "Negotiated TLS1.3 group|Cipher is|Protocol"
ssh -Q kex | grep mlkem
ssh -o KexAlgorithms=mlkem768x25519-sha256 host 'echo ok'
```

If a path cannot negotiate the hybrid group, record it as a compatibility exception
(client, owner, reason, expiry date) — do not remove the hybrid group to make it pass.

### Step 5 — Data at Rest

Data encrypted today can be decrypted later; long-lived data is the P0 here.

- **Envelope encryption**: keep a KEK/DEK split. Data keys wrap with ML-KEM-derived
  secrets or AES-256-GCM key wrap; store the scheme version alongside the ciphertext.
- **Symmetric**: AES-256-GCM (or ChaCha20-Poly1305). Never AES-128 for new data,
  never ECB, never static IVs. 256-bit symmetric is already quantum-resistant at
  Grover's bound — the migration is about *key wrapping and derivation*, not the cipher.
- **Hashing**: SHA-256/SHA-384/SHA-512 or SHA-3. Migrate off MD5/SHA-1 everywhere,
  including non-security uses that leak into security decisions.
- **KDF**: HKDF-SHA-256+ / Argon2id for passwords. PBKDF2 only where mandated.
- **Backups and replicas count.** A migrated primary with unmigrated backups is not
  migrated. Enumerate: snapshots, object storage, warehouse exports, log archives,
  laptop copies.
- **Never re-encrypt in place without a tested restore path**; do it as a dual-read /
  dual-write window with a versioned format.

### Step 6 — Symmetric and Hash Cleanup

Sweep the codebase for the boring failures that survive algorithm migrations:

- Hardcoded keys/IVs/salts in source or fixtures
- `random`/`Math.random` used for anything security-relevant (must be CSPRNG)
- ECB mode, fixed IVs, missing authentication (GCM/CCM/Poly1305)
- SHA-1/MD5 in signatures, HMACs, password storage, ETags used as integrity
- Truncated HMACs, hand-rolled constant-time comparisons (`==` on tags/secrets)
- Base64 used as "encryption"
- Certificates and pin sets with 1024-bit RSA or SHA-1 signatures

Each item is a finding with a fix, even if it is not strictly a PQC item — auditors
read them as part of the same posture.

### Step 7 — Signatures and Tokens

| Artifact | Target |
|---|---|
| JWT/JOSE | `ML-DSA-65` (`alg: ML-DSA-65`) preferred; hybrid or ES256 during transition; allowlist `alg` server-side, never trust the header |
| Code / package signing | ML-DSA-65 with classical co-signature until the whole chain verifies PQC |
| Firmware / OTA | LMS/HSS or SLH-DSA for long-lived roots; ML-DSA for frequent signing |
| Documents | ML-DSA-44/65, or hybrid PAdES until readers support PQC |
| Certificates | ML-DSA in X.509 (RFC 9881 / ITU-T); hybrid chains during transition |
| Session cookies | Opaque server-side sessions beat signed cookies; if signed, rotate to ML-DSA-capable signer |

Signature migration rules:

- **Verify both, sign new.** Accept classical signatures for a defined window while
  emitting only PQC/hybrid signatures. Track the window and the verifier versions.
- **Key size sanity**: ML-DSA-44/65/87 ≈ 128/192/256-bit security; SLH-DSA is
  hash-based (large signatures, tiny public keys, conservative assumptions).
- **Statefulness**: LMS/HSS are stateful — never sign from two replicas with the same
  key. Prefer SLH-DSA or ML-DSA if you cannot guarantee single-writer.
- **Token libraries lag.** If the JWT library cannot emit ML-DSA, do not fake it with a
  custom header; mark the item blocked with the upstream issue and keep the classical
  path pinned to the strongest available (ES256/RS256-3072+, never `none`, never HS256
  with a shared public secret).

### Step 8 — Verify

Nothing is "done" until measured. Capture, per changed surface:

- Negotiated TLS group and cipher (`openssl s_client`, `sslyze`, browser devtools)
- SSH KEX and host key algorithm in use
- Signature algorithm and key size on real artifacts (JWT decoded, cert parsed,
  package signature verified with the PQC-capable tool)
- Round-trip: sign→verify, encrypt→decrypt, wrap→unwrap across **all** supported
  versions, including old ciphertext
- Interop matrix: every client class (browser, mobile, service, device, third party)
  against the new server
- Regression suite green, plus a negative test proving a forbidden algorithm is rejected
- Rollback executed once in staging, not just documented

Record each result as a row in the report's evidence table with the exact command.

### Step 9 — Lock In

Prevent drift so the migration does not silently decay:

- CI gate: fail the build if a forbidden algorithm, key size, or cipher suite appears
  (wire `pqc_scan.py --fail-on high` into the pipeline).
- Startup assertion in the crypto module (policy loaded, no forbidden primitive reachable).
- Config as code with the hybrid group ordering committed and reviewed.
- Dependency pinning + a watch on PQC support in each crypto library.
- A dated review of compatibility exceptions; they expire, they do not linger.
- Documented runbook: how to add an algorithm, rotate a key, and roll back a wave.

### Step 10 — Report

```markdown
# Post-Quantum Readiness Report — [System]

**Date:** [YYYY-MM-DD] · **Scope:** [repos/services] · **Standard:** [CNSA 2.0 / IR 8547 / policy]

## Verdict
[Migrated / Partially migrated / Inventory only] — with the single sentence that justifies it.

## Posture Summary
| Surface | Before | After | Evidence |
|---|---|---|---|
| Public TLS | ECDHE-X25519 / ECDSA P-256 | X25519MLKEM768 / ML-DSA-65 | `openssl s_client` output |
| SSH | curve25519-sha256 | mlkem768x25519-sha256 | `ssh -Q kex` |
| Data at rest | AES-256-GCM, RSA-2048 wrap | AES-256-GCM, ML-KEM-768 wrap (v2 format) | round-trip test |
| JWT | RS256 | ML-DSA-65 | decoded token |

## Findings
| ID | Location | Purpose | Algorithm | Risk | Status | Owner |

## Compatibility Exceptions
| Client / system | Reason | Owner | Expiry |

## Residual Risk
[What remains classical, why, and by when.]

## Evidence
[Exact commands + captured output per row above.]

## Next Waves
[Ordered, with dates.]
```

Report honestly: "partially migrated with three exceptions" beats a clean-sounding
claim that collapses in the first audit. Mark unverified items unverified.

## New Project Setup

Start PQC-ready instead of migrating later:

- Dependencies: OpenSSL 3.5+/BoringSSL/AWS-LC, or a runtime with native ML-KEM/ML-DSA
  (Go 1.24+, Rust `aws-lc-rs`/`rustls` with PQC provider, Node 22+ via OpenSSL 3.5).
- TLS: TLS 1.3 only, hybrid group first in the list, AEAD ciphers only.
- Data: AES-256-GCM with envelope encryption from day one; versioned ciphertext format;
  keys in KMS/HSM, never in the repo.
- Signing: ML-DSA from the start for internal artifacts; hybrid for anything public.
- Tokens: short-lived, allowlisted `alg`, PQC-capable signer.
- Enforce via the crypto module + CI gate from commit one.

## Common Failure Modes

| Failure | Why it hurts | Do instead |
|---|---|---|
| Big-bang cutover | One incompatible client = outage | Wave per surface, feature-flagged, reversible |
| Removing classical fallback early | Breaks old clients silently | Hybrid negotiation, exceptions tracked with expiry |
| Copying a "PQC" snippet from a blog | Unvalidated/incorrect parameters | FIPS-validated library + published parameter sets |
| Migrating only the primary DB | Backups remain harvestable | Include snapshots, replicas, exports, archives |
| Ignoring certs and trust stores | Handshake still ECDSA | Migrate chains, roots, pin sets |
| Trusting the JWT `alg` header | Algorithm confusion | Server-side allowlist, verify with pinned key type |
| Custom key derivation "for PQC" | Novel crypto, no assurance | HKDF/standard KDFs from the library |
| Claiming done from config alone | Runtime may negotiate classical | Capture negotiated group/sig as evidence |

## Handling the Scanner Output

`scripts/pqc_scan.py` is a heuristic inventory skeleton:

```bash
python3 <skill-dir>/scripts/pqc_scan.py .                      # text summary
python3 <skill-dir>/scripts/pqc_scan.py . --format json        # machine-readable
python3 <skill-dir>/scripts/pqc_scan.py . --fail-on high       # CI gate (exit 1)
python3 <skill-dir>/scripts/pqc_scan.py . --include '\.(py|go|java)$'
```

Findings carry `file`, `line`, `algorithm`, `purpose`, `severity`, `snippet`. Treat it
as a starting inventory: it does not follow data flow, resolve library versions, or see
runtime negotiation. Confirm every high finding by reading the code and the config.

## Notes on Reference Material

This skill is self-contained. If a task needs deeper tables (per-language API mappings,
provider-specific configuration matrices, CBOM field definitions), generate them for the
specific stack in the workspace rather than relying on stale external docs — and record
the source and retrieval date in the report.
