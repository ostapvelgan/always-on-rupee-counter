# Source status — which source builds which published file

Verified on 2026-11-25 by building this repository's sanitized tree in an isolated temporary copy: Lichii builds with the
owner's own decoded `text.bin`/`PaNumDisplay_00.buil` and Python 3.13 + keystone/unicorn; HSML builds with llvm-mingw
(clang 23.1.5, the version Longshot 3.0.0's launcher installs). Published files = the GameBanana downloads listed in `RELEASES.md`.

| Published file | Source | Build | Result |
|---|---|---|---|
| Lichii `always-on_rupee_counter_v10_-_wallet_upgrade_colors_-_current_only/max.zip` (v1.0a/b) | `lichii/wallet-upgrade-colors/` on top of the v0.9 counter (`lichii/src/rupee/rupee.s`) | two stages: `lichii/build.py --only rupee-current-only rupee-current-max` → `wallet-upgrade-colors/build_wallet_v1.py` | `subsdk7` + IPS **byte-identical** (both); the built ZIP has the test README (published ZIP: release README) |
| HSML `always-on_rupee_counter_v12_-_current_only/max_hsml_.zip` (v1.2e/f) | `hsml/src/mods/rupee`, `hsml/runtime` (release revision) | `hsml/runtime/build.ps1 -Only rupee` | DLL **byte-identical** (both) |
| (not published) Lichii v1.1 reward-colour sync | `lichii/v1.1b-recovery-candidate/` (unverified candidate) | see its README | not verified; never published |

Byte-identical results depend on the same toolchain versions; other compilers will build working but different binaries.
No gameplay test was run as part of this check.

Runtime revision: `hsml/runtime/hhs_rt.c` and `include/hos.h` are the revision released with these DLLs (the same files are in the
published Infinite Magic v1.0 (HSML) Source ZIP). A later revision (in the Hyrule Masquerade repository) adds optional
`hos_mem_region`/`hos_main_build_id` hooks and builds different, untested DLLs for these mods.
