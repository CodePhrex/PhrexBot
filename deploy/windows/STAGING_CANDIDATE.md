# PUC-03.7d — Integrated Windows staging candidate

After both CI matrix jobs (including clean offline Python 3.13 dependency installation and regressions) succeed, the assembly job downloads only the source and dependency artifacts from the same run and exact checkout SHA, independently fetches the pinned wrapper/notice, validates both input manifests, and rejects a different commit, Python platform, requirement digest, lock, wheel hash or wrapper hash. It writes an integrated ZIP and file-level SHA-256 manifest. The source ZIP remains nested and the dependency lock and wheel files are retained. No install or service registration occurs.

The archive does **not** bundle a Python interpreter, a service configuration, live data, tokens, deployment scripts or any authorization to install. It is a staging-only component set and must not be copied onto the running installation. Actual staging must independently verify the artifact's provenance, select a reviewed compatible interpreter and least-privilege service configuration, test startup/shutdown, provider authorization, Sentinel readiness, rollback and exclusive activation. The baseline service and credentials remain unchanged. The 2.15.0 wrapper is a staging choice, not authorization to replace 2.12.0.

### Cross-platform requirements provenance

Windows may materialize CRLF working-tree line endings, while the app source artifact contains exact Git blob bytes. CI now writes the committed requirements bytes into a new sibling input file and resolves and hashes that same file. It leaves the original checkout untouched. Assembly continues to require exact matching requirements digests; no line-ending normalization, hash relaxation or acceptance bypass occurs at verification time.
