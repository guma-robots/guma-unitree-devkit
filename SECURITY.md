# Security & Physical Robot Safety Policy (`guma-unitree-devkit`)

- **Clean-Room Release Verification**: Before release, this repository is scanned fail-closed for secrets, credentials, internal network addresses, non-UTF-8/binary blobs, bytecode caches, and Git hook hygiene.
- **Strictly Offline & Read-Only**: All `guma` CLI subcommands operate strictly on local regular files (rejecting symlinks, UNC/network paths, device paths, and files exceeding 2 MiB) and environment variables. The CLI never opens actuator sockets, never sends live motor or CAN write frames, and never transmits telemetry over the network.
- **XML & JSON Hardening**: XML parsing rejects `<!DOCTYPE` and `<!ENTITY` declarations fail-closed. JSON loading rejects duplicate object keys, nonstandard `NaN`/`Infinity` constants, oversized integers, and excessive nesting depth (>32).
- **Physical Robot Safety**: Offline snapshot validators use synthetic QA default thresholds and never replace simulation dry-runs (`unitree_mujoco`), wired hardware emergency stops, or load-rated overhead gantries on physical Unitree humanoids and quadrupeds.
- **Responsible Disclosure**: Report security concerns via https://www.lllrobots.com/en/contact.html#rfq-form or `+86 400-160-6010`.
