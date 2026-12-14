# Changelog

All notable changes to the quantum-safe skill will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — 2026-12-14

### Added
- Initial release of the `quantum-safe` skill for post-quantum cryptography migration.
- **SKILL.md** — Self-contained methodology: seven non-negotiable rules, the ten-step
  workflow (Preflight → Inventory → Plan → Crypto Module → Key Exchange → Data at Rest →
  Symmetric & Hash Cleanup → Signatures & Tokens → Verify → Lock In → Report), hybrid
  algorithm tables, reference TLS/SSH/Envoy configurations, JWT and signing targets,
  new-project defaults, common failure modes, and a report template.
- **scripts/pqc_scan.py** — Heuristic cryptographic inventory scanner. Detects
  RSA/DSA/DH/ECDSA/ECDH/X25519/Ed25519 usage, weak hashes and ciphers, TLS/SSH
  configuration directives, and JWT algorithm choices; emits text or JSON findings with
  severity and a CI gate (`--fail-on`).
- **evals/evals.json** — 8 test cases (6 positive triggers + 2 near-miss negatives).
- **LICENSE** — MIT License.
- **CHANGELOG.md** — This file.

### Credits
- Ported and adapted from the `quantum-safe` skill by **Dr. Alvaro Cintas**
  (`DrCintas/quantum-safe`). Original structure, workflow, and reference-file system
  preserved; frontmatter, packaging, scanner, and eval suite added by Skill Foundry.
- Standards referenced: FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), FIPS 205 (SLH-DSA),
  RFC 10024 (hybrid key exchange), NSA CNSA 2.0 and advisory PP-26-4956, NIST IR 8547.

### Coverage
- **Algorithms:** RSA, DSA, DH, ECDSA, ECDH, X25519, Ed25519 → ML-KEM-512/768/1024,
  ML-DSA-44/65/87, SLH-DSA, hybrid X25519MLKEM768 and secp256r1MLKEM768.
- **Surfaces:** application code, dependencies, TLS/HTTPS, SSH, IPsec/IKEv2, mTLS,
  JWTs/JOSE, code and package signing, certificates, encrypted data at rest and backups.
- **Outputs:** prioritized inventory/CBOM, migration plan with rollback, crypto-agile
  module, verification evidence, readiness report.
