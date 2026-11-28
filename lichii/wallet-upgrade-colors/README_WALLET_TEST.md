# Hyrule HUD Suite — Rupee Wallet Colors v1.0 (Lichii 177 experimental)

The **two import-ready ZIPs in `release/` are candidates for user testing, not a verified public v1.0 release.** There is no game executable or original Nintendo texture in this source package. The game-owned counter style is retained.

## Target behavior

- Wallet maximum **200** -> original green `Obj_Rupee_Green` icon
- Wallet maximum **500** -> blue `Obj_Rupee_Blue` icon
- Wallet maximum **1000** -> red `Obj_Rupee_Red` icon
- Other/unknown -> green fallback

This changes the icon to match **wallet capacity**, not the player's current rupee balance. The underlying request and notification state machine remains the v0.9 logic, including handing control to shops/events. The branch checks for a new tier while the counter is owned, and closes/reopens it through the existing game's native transition rather than writing into the native icon object.

## Grounding and limitations

- The existing v0.9 source hardcoded `Obj_Rupee_Green` in its native request. This proof of concept selects among `Obj_Rupee_Green`, `Obj_Rupee_Blue`, and `Obj_Rupee_Red` at that call site.
- Native function `main+0xA676A0` is called in the game's own UI population at `main+0xA6790C`, and its return is assigned to the `RupeeTotal` UI field. That strongly suggests the wallet-maximum getter, but **the numeric result is not independently verified in Lichii**.
- The blue/red icon *resource names* are candidate names. Actual availability / visual results have **not** yet been validated in-game.
- If the game returns a different capacity (e.g. 0/unknown), the icon remains green; the log exposes the raw value.
- The build retains the registered IPS bytes from v0.9 verbatim. `subsdk7` is the only executable file that changed.

## In-game test

1. Back up the game save and use a disposable Lichii profile. Import **only one** of `release/Always-On Rupee Counter v1.0 - ... - WALLET TEST.zip`; **disable all prior Rupee variants**. Do not enable both simultaneously (same `subsdk7`).
2. Keep HUD of Time v1.3, Edge-to-Edge v0.4, and Ultrawide enabled for an integration run, but first verify the counter alone if any unexpected behavior appears.
3. Test separate save states with wallet capacities 200, 500, and 1000; confirm the actual **icon** color, text/digits, and HUD placement, not only the current rupee count. If you can, upgrade a wallet during active gameplay and confirm it refreshes.
4. Confirm spending and picking up rupees **does not** change the icon if the wallet tier is unchanged. Verify the event/shop counter, dialogue, pause/title, scene changes, and auto-save notice still work.
5. Capture `%APPDATA%\lichii\log\eden_log.txt` before restarting the emulator, especially lines containing `[rupee] wallet max=`. Expected hex: `000000c8` (200), `000001f4` (500), `000003e8` (1000).
6. On **Unmapped Read/Write**, quit without saving, disable v1.0, and return to known-working v0.9. If a colored icon fails to appear, send screenshot and log; do not release it.

## Offline build and verification

From this source directory, with Python 3 and LLVM AArch64 `clang`/`ld.lld`/`llvm-objcopy`:

```sh
python build_wallet_v1.py
python verify_wallet_v1.py
```

The build uses the unmodified v0.9 releases in `Hyrule HUD Suite/dist/`, the modified source `Hyrule HUD Suite/src/rupee/rupee.s`, and **the original suite's NSO packaging routine** extracted from `hhs/core.py` (the package does not require Keystone). It does not embed, inspect, or redistribute game executable bytes. The two v0.9 baseline modules have been reproduced **byte-for-byte** using the LLVM toolchain before modifying the source.

`Hyrule HUD Suite/hhs/mods.py` still identifies the old v0.9 release; this test uses its own script so that the working suite's standard five-release build remains untouched. Integrate v1.0 into the normal release builder only after live testing.

**Static check results:** two candidate builds compiled (3356-byte module text, under one 4096-byte page); NSO segment hashes verified; variants differ in only the one byte controlling current-only vs current/max; original IPS files match v0.9 exactly; no direct IPS overlap with three companion Time/Edge releases and 20 archived Ultrawide patches. Full Unicorn execution tests were **not run** in this environment because Unicorn/Keystone are not installed. New test scenarios have been included in `tests/test_rupee.py` but are also not run here.
