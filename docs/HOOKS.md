# Hooks — Always-On Rupee Counter

Where the mod attaches to the game. Addresses are offsets into the game's `main` executable
(title 0400486024DEC000, update v131072, Build ID E0F3CCFAF50065AE4EA01EB5AEB13B1A45DA3348).
On the PC recompilations a main offset `X` is the guest function `f_<0x80020000 + X>` (e.g. 0x340A498 → `f_8342A498`).

## Lichii edition — IPS records of the published packages

Every record the published IPS writes. Hook sites get a branch into a bridge in main's code cave; the bridge jumps
through a pointer slot that the mod's `subsdk` module fills at start-up (so the patch is inert without the module).

### `always-on_rupee_counter_v10_-_wallet_upgrade_colors_-_current_only.zip`

| Main offset | Bytes | Registry note |
|---|---|---|
| 0x33C3C80 | 4 |  |
| 0x340A5C0 | 4 |  |
| 0x3C46840 | 24 |  |
| 0x3C46858 | 28 |  |

### `always-on_rupee_counter_v10_-_wallet_upgrade_colors_-_current_max.zip`

| Main offset | Bytes | Registry note |
|---|---|---|
| 0x33C3C80 | 4 |  |
| 0x340A5C0 | 4 |  |
| 0x3C46840 | 24 |  |
| 0x3C46858 | 28 |  |

## HSML edition — hook sites (compiled into the DLL)

Kinds: `call` = the call instruction at `at` (to `target`) is redirected to the host function;
`entry` = a hook on a function's first instruction; `guard`/`callee` see the site file's `about`.

### `rupee.json` — Always-On Rupee Counter

> Lichii registry mods.rupee: scheduler 0x340A4C0 (bl 0x33983C0); settled close 0x33C3B80 (mov x0, x19), here the call after it (bl 0x2CDEF0 at 0x33C3B88) in f 0x33C3B10, skipping to 0x33C3BA4 as the Lichii bridge did

| id | kind | at | target | host function |
|---|---|---|---|---|
| scheduler | call | 0x340A4C0 | 0x33983C0 | `hhs_sched_hook` |
| settled-close | guard | 0x33C3B88 | 0x2CDEF0 | `hhs_rupee_defer_close` |
