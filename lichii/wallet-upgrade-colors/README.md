# Lichii v1.0 Wallet Upgrade Colors — the published Lichii edition
This is the source of the **published** Lichii Always-On Rupee Counter (v1.0 Wallet Upgrade Colors). It is a small,
separate pipeline on top of the v0.9 counter:

1. Build v0.9 with the main Lichii builder and put the two ZIPs in `Hyrule HUD Suite/dist/` (or point `HHS_RUPEE_V09_DIR` at them):
   `python ../build.py --text <text.bin> --plate <PaNumDisplay_00.buil> --only rupee-current-only rupee-current-max --out "Hyrule HUD Suite/dist"`
2. Assemble the wallet module with llvm-mingw (`HHS_LLVM_MINGW`) and pack it:
   `python build_wallet_v1.py --out out`   (run from this folder; it imports its sibling scripts, so do not use `python -I`)

`Hyrule HUD Suite/src/rupee/rupee.s` here is the **wallet** version of the counter (icon by wallet capacity: 200 green,
500 blue, 1000 red); `../src/rupee/rupee.s` is the v0.9 counter it extends. `Hyrule HUD Suite/hhs/core.py` is the build-library
version this pipeline was written against (it only borrows the NSO packer).

Verified 2026-11-25: the produced `subsdk7` and IPS are byte-identical to the published GameBanana files for both variants;
the ZIP's README.txt is the test wording (the published ZIP carries the release README). Changes for this repository: toolchain
discovery (`HHS_LLVM_MINGW`), `--image-base=0` (required by current ld.lld; output unchanged), `/mnt/data` fallback → `HHS_RUPEE_V09_DIR`.
`verify_wallet_v1.py` is the original author-side checker and still refers to its own sandbox inputs.
