# PUC-03.7c — Wrapper provenance and staging candidate

The observed installed WinSW 2.12.0 x64 file matches release size, source commit metadata and the SHA-256 of the independently maintained pinned WinGet package manifest in the wrapper pin. The executable was observed as unsigned; checksum consistency is not Authenticode validation or a security audit.

WinSW 2.15.0 x64 is selected for **staging review only**, because its official release asset provides a SHA-256 digest and its release notes include privilege restriction and logging improvements. This is not authorization to upgrade the existing service. The current 2.12.0 binary remains the verified existing baseline pending version compatibility, security, identity/ACL and rollback review.

The isolated wrapper-candidate workflow downloads the exact pinned official asset and matching MIT license from the upstream source commit, validates size and SHA-256 for both, and uploads them only after fixture tests and verification. It never executes the executable or registers a service. The resulting artifact includes the verification manifest and is not an installer. Upstream release data and the independently pinned WinGet reference are in wrapper-candidate.json. Re-review any future changes to the pin, URLs or license.

Full Windows assembly must combine independently reviewed app source, locked runtime dependencies, suitable interpreter, reviewed wrapper/configuration and approved staged acceptance; no automatic installation or live service replacement.
