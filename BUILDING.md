# Building Always-On Rupee Counter

Nothing in this repository is game data: each build reads the player's **own** dump of The Legend of Zelda: Ocarina of Time
(Switch 2, title 0400486024DEC000, update v131072, main Build ID E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348).
Run `python tools/check_env.py` first.

## Configuration
| Variable | Used by | Meaning |
|---|---|---|
| `HHS_ANALYSIS` | Lichii build/tests | Folder with your decoded `text.bin` (main .text) and `PaNumDisplay_00.buil`. Default: `../.hud-analysis` next to the builder |
| `HHS_PYDEPS` | Lichii build/tests | Optional extra Python path holding `keystone`, `unicorn`. Default: `$HHS_ANALYSIS/deps`; or just `pip install -r lichii/requirements.txt` |
| `HHS_LLVM_MINGW` | HSML build | llvm-mingw root (contains `bin\x86_64-w64-mingw32-clang.exe`). Default: newest under `%LOCALAPPDATA%\LongshotLauncher\toolchains` |
| `HHS_PYTHON` | HSML build | Python for the site generator. Default: `py -3` |
| `HHS_PORT_EXES`, `HHS_MANAGER_APP` | `verify_port_symbols.ps1` only | Port exes to check, and the archived Manager PE reader it needs |

## Lichii edition
Requirements: Python 3.10+ and `pip install -r lichii/requirements.txt`; from your own dump, the decompressed `.text` segment of
`main` saved as `text.bin` and the layout `PaNumDisplay_00.buil` (from `UI/Layout2Archive/Common...blarc`). The builder checks
the `.text` fingerprint against `lichii/registry/memory_registry.json` and every hooked instruction, and refuses anything else.
```
cd lichii
python build.py --text <HHS_ANALYSIS>/text.bin --plate <HHS_ANALYSIS>/PaNumDisplay_00.buil --only rupee-current-only rupee-current-max --out ../build/lichii
python -m unittest discover -s tests -v
```
Output is deterministic: identical inputs give byte-identical ZIPs.

## HSML edition (Windows)
Requirements: Windows PowerShell 5.1, Python 3.10+, llvm-mingw (the one Longshot's launcher downloads works).
```
powershell -ExecutionPolicy Bypass -File hsml\runtime\build.ps1 -Only rupee -OutRoot build\hsml
powershell -ExecutionPolicy Bypass -File hsml\runtime\tools\make-package.ps1   # see its header for -Template/-Config
```
DLLs land in `build\hsml\out\<mod>\<variant>\`. The site tables are regenerated into `build\hsml\gen\`.

## Legacy native edition
`legacy-native/` is the retired rebuild-into-the-game installer. Reference only.

## The published Lichii edition (v1.0 Wallet Upgrade Colors)
It is built in two stages: first the v0.9 counter above, then `lichii/wallet-upgrade-colors/` (see its README):
```
cd lichii/wallet-upgrade-colors
python ../build.py --text <text.bin> --plate <PaNumDisplay_00.buil> --only rupee-current-only rupee-current-max --out "Hyrule HUD Suite/dist"
python build_wallet_v1.py --out out      # needs HHS_LLVM_MINGW (clang, ld.lld, llvm-objcopy); do not run with python -I
```
