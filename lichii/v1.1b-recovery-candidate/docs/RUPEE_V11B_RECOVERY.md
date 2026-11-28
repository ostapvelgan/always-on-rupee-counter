# Always-On Rupee Counter v1.1b — Reward Color Sync (TEST ONLY)

**This build is an experimental startup/regression fix. It is not ready for a public release.**

## Root cause discovered

In the v1.1 assembly, `v5_hook1` now invoked `reward_recolor` immediately before calling the game's original native scheduler (`main+0x33983C0`). The new helper changed the caller-saved `x0` register and failed to restore it. The native scheduler expects `x0` to contain the scheduler object and dereferences it (`[x0 + 0x6e]`, etc.). An invalid value here can cause startup/notification failure or an unmapped memory access. The new version explicitly executes `mov x0, x19` before the native call, restoring the original scheduler argument.

The original v1.1 also called a previously unverified `menu_recolor` helper every frame. To isolate the regression and avoid potentially unsafe icon-wrapper access, **this Stage A build completely removes the new menu-texture function**. Do not expect the pause/inventory Rupee icon to change in this test. That feature should be restored only after the reward path is confirmed stable and the menu's native icon-wrapper contract is verified in-game.

## What this experimental candidate tests

- Reuses the already-working v1.0 `Obj_Rupee_Green/Blue/Red` icon selection, mapping wallet maximum 200 to green, 500 to blue, and 1000 to red.
- Attempts to recolor the **native upper-right Rupee reward notification** only when its queued request has a known rupee icon and the game's expected owned buffer.
- Does **not** recolor the pause/inventory menu yet.
- Preserves both **Current Only** and **Current & Max** display variants.
- Uses the same game-executable IPS hook bytes as v1.0 and the same dedicated `subsdk7` module slot. No other HUD releases are modified.

## In-game verification on Lichii Build 177

1. Make a save backup and create a disposable test profile. Disable v1.1, v1.0, v0.9, and every other Rupee mod before enabling **one** v1.1b variant (only one `subsdk7` at once).
2. Restart Lichii and load a save. Confirm the game boots and the bottom-left always-on Rupee display remains green/blue/red as expected. Check that `eden_log.txt` contains `[rupee] module ready`.
3. Collect a Rupee reward from a chest or minigame, verify whether the upper-right reward icon matches the wallet tier. If it does not change, preserve a screenshot and the log; that means the reward path may differ from the expected NumDisplay scheduler request.
4. Open the pause menu and confirm it works normally. **The separate pause-menu icon is intentionally unchanged by this build.**
5. Verify HUD of Time v1.3, Edge-to-Edge v0.4, Ultrawide v1.2, shop counter handoff, and save/location notices as feasible.
6. Copy `%APPDATA%\lichii\log\eden_log.txt` before restarting. If the emulator reports `Unmapped Read` or `Unmapped Write`, or the game fails to load, quit without saving and return to known-good v1.0.

## Static verification

- Both module variants compiled to 3,684 bytes of executable text, below the 4 KiB limit.
- Original v1.0 IPS patches are carried forward byte-for-byte.
- Original module packaging and NSO SHA-256 segment digests validated.
- Current Only and Current & Max builds differ by exactly one code byte (display mode).
- No direct IPS or subsdk collision detected with three companion HUD release patches, 19 archived Ultrawide samples, and one additional Ultrawide v1.2 ZIP.
- **No actual emulator or render test has been performed in this environment.**

This release does not bundle original game files, textures or decrypted executables. Rebuild within the existing Hyrule HUD Suite project using `python tools/build_rupee_v11b.py --baselines dist` after placing both original v1.0 release ZIPs in the `dist/` folder.
