# Runtime vulnerability review — pending approval

## Evidence and decision

The base inference image from [runtime CI run 49362551206](https://github.com/salmagarboune/secure-model-supply-chain/actions/runs/49362551206) was built, smoke-tested and scanned successfully. Its release was **denied** by policy:

| Severity / status | Count |
|---|---:|
| Total findings | 196 |
| CRITICAL | 0 |
| HIGH with a fix reported | 0 |
| HIGH without a fix reported | 47 |
| Distinct CVEs among the 47 | 11 |
| Approved exceptions | 0 |

This is not a clean image or an approval to publish. Absence of a reported fix is not absence of risk. The scan is a dated snapshot, not a guarantee of current vulnerability status.

Base build: Debian 13.8, non-root UID/GID 10001. Docker image ID: `sha256:4466001646c31ab92bdc7b36c0b566d357ce463996333d0711d3abb2e9fc9391`. The Trivy archive representation reports image ID `sha256:7eeab73a5a092a2d04ee719c3b2046e073abc931a3a5fe7ebbbad9f146235799`. All 13 ordered root filesystem layer DiffIDs match the Docker inspection. Neither ID is a published registry manifest digest.

## Individual findings and review questions

The following are **review hypotheses**, not determinations of non-exploitability. Consult the linked Debian advisories and current scanner records before approval. The package counts refer to the report above.

| CVE | Affected package family (records) | Exposure to investigate and compensating controls |
|---|---|---|
| [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | util-linux (9) | Determine whether the vulnerable privileged operation is reachable. Verify no added capabilities, no privilege escalation, no host filesystem access or privileged mount operations. |
| [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | util-linux (9) | Review advisory prerequisites and actual mount/namespace utilities. No privileged workload or untrusted mount paths are intended. |
| [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | util-linux (9) | Check namespace and privilege boundaries, binaries and setuid bits. The predictor accepts arrays, not commands. |
| [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | util-linux (9) | Check advisory prerequisites and utility reachability; apply RuntimeDefault seccomp and drop ALL capabilities. |
| [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | libacl1 (1) | Review privileged ACL/path processing and symlink handling. Read-only root, fixed mount paths and no arbitrary filesystem API reduce exposure but do not prove safety. |
| [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | ncurses (4) | Inspect terminal database/infocmp exposure and whether untrusted terminal definitions could reach vulnerable code. No interactive terminal or shell API is intended. |
| [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373) | libsqlite3-0 (1) | Review FTS5 exposure and SQLite build options. The inference endpoint does not implement database ingestion or SQL queries. |
| [CVE-2026-119374](https://security-tracker.debian.org/tracker/CVE-2026-119374) | libsqlite3-0 (1) | Check corrupted FTS5 database input reachability; inspect both initializer and predictor. |
| [CVE-2026-119379](https://security-tracker.debian.org/tracker/CVE-2026-119379) | libsqlite3-0 (1) | Check SQLite session-extension/changeset reachability, including native libraries. No changeset API is intended. |
| [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | libsystemd0, libudev1 (2) | Check systemd-homed daemon/socket presence and IPC exposure; no host PID, IPC or host filesystem access is intended. |
| [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | perl-base (1) | Check Archive::Tar and Perl usage; no user-controlled archive upload is intended. ModelKit extraction is performed by KitOps only after verification. Apply resource limits. |

The nine util-linux records per CVE are bsdutils, libblkid1, liblastlog2-2, libmount1, libsmartcols1, libuuid1, login, mount and util-linux. Repeated package records are not 47 distinct CVEs.

## How to complete the review

- Inspect `deployment/Dockerfile`, `deployment/final/Dockerfile`, `deployment/final/render.py`, and the generated KServe deployment / effective Pod security context.
- Download the base and final image workflows' security evidence, including the new read-only, network-isolated `exposure.json` / `final-exposure.json`. Inventory results and security settings are supporting evidence, not an exhaustive reachability analysis.
- Assess each CVE's applicability, exploit prerequisites, affected package version, residual impact, and patch/removal options. A final-serving image adds KitOps and Cosign to the base, so it must be independently scanned and reviewed.
- Prefer remediation. If a residual unfixed HIGH is genuinely justified for this local academic demonstration, obtain explicit team review of that exact CVE, package, installed version and image scope. Record the rationale, compensating controls, evidence, reviewer and expiration in `security/runtime-vulnerability-exceptions.json` through a reviewed PR. Do not add blanket exceptions.
- The gate binds the scan to the inspected ordered root filesystem layer IDs and does not accept findings based on unknown, expired, incomplete or out-of-scope exceptions. CRITICAL and fixable HIGH findings cannot be excepted. A declared reviewer field is not proof of approval: retain the actual PR review.
- Run the final-serving CI again after any approved change. Never publish an image when the gate denies it.

**Current disposition: blocked; no exceptions approved.** The signed ModelKit can be independently verified. Controlled negative admission tests do not require an approved inference runtime, and do not constitute an authorized serving deployment.
