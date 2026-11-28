# Rupee Wallet Color Sync — v1.1b recovery overlay

Copy this overlay's `src/`, `tools/`, `tests/`, and `docs/` folders over a **copy** of the existing Hyrule HUD Suite project. Preserve the working v1.0 files; do not overwrite them.

The fix restores the original `x0` scheduler input after the new reward helper. The separate pause-menu recolor function is intentionally absent in this first safer retry. The two ready-made test ZIPs are supplied separately.

Build locally with existing source dependencies:

```bash
python tools/build_rupee_v11b.py --baselines dist
python -m unittest discover -s tests -p test_rupee_reward_boot_regression.py -v
```

The first command requires the original v1.0 Current Only and Current & Max releases in `dist/`. Runtime validation must be performed in a backed-up Lichii 177 test profile.
