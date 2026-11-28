// Always-On Rupee Counter, suite build (both display variants share this file).
//
// The routine is the in-game-verified v0.7 logic (v0.5 gate/ownership state machine,
// v0.6 Current Only argument, v0.7 notification call). What changed for the suite:
//   * It runs in its own module (see src/common/module.s) instead of a code cave in
//     main, so it no longer competes with Ultrawide or Lichii built-ins for padding.
//     Main functions are reached through mcall/mjump/mload (main base + offset).
//   * State (0x40 bytes) lives in this module's data page (+0x140), not in main's BSS.
//   * Edge-to-Edge is followed through the registered edge_shift slot: the counter's
//     X is -2782 - 2 * shift (hearts move `shift` left, NumDisplay's root `shift`
//     right), for any Ultrawide screen variant, instead of the fixed -4099.
//   * RUPEE_SHOW_MAX (build.py): 1 = "Current & Max", 0 = "Current Only".
//
// Hooks (registry: mods.rupee): the bridge for main+0x340A4C0 jumps to v5_hook1 with
// the game's x0 (NumDisplay scheduler) and LR; the bridge for main+0x33C3B80 jumps to
// v5_hook2 with x19 = part.
//
// State block, x20 (DATA_PAGE + 0x140), starts zeroed:
//   +0 owned   +1 request pending (ours)   +2 moved   +3 gate (this frame)
//   +4 gate last logged   +5 closing   +6 defer logged
//   +8 stable gate frames   +0xc cooldown frames   +0x10 lost count
//   +0x18 our part controller
//
// Log lines are "[rupee] <event> <hex>" in the emulator log, plus a ~1 Hz
// "[rupee] s" state sample.

module_init:
    need_word HOOK_RUPEE_SCHEDULER_LO, HOOK_RUPEE_SCHEDULER_HI, SIG_RUPEE_SCHEDULER_LO, SIG_RUPEE_SCHEDULER_HI
    need_word HOOK_RUPEE_SETTLED_CLOSE_LO, HOOK_RUPEE_SETTLED_CLOSE_HI, SIG_RUPEE_SETTLED_CLOSE_LO, SIG_RUPEE_SETTLED_CLOSE_HI
    slot_addr SLOT_RUPEE_CLOSE_LO, SLOT_RUPEE_CLOSE_HI
    mov x12, x10
    slot_addr SLOT_RUPEE_SCHED_LO, SLOT_RUPEE_SCHED_HI
    adr x11, v5_hook2
    stlr x11, [x12]
    adr x11, v5_hook1
    stlr x11, [x10]                   // published last: this slot is the handshake
    adr x0, init_ok_text
    adr x1, init_failed_text
    b init_log

init_ok_text: .ascii "[rupee] module ready\n"
init_failed_text: .ascii "[rupee] bridge unavailable\n"
init_failed_end:
    .balign 4


v5_hook1:
    stp x29, x30, [sp, #-0x60]!
    mov x29, sp
    stp x19, x20, [sp, #0x10]
    stp x21, x22, [sp, #0x20]
    stp x23, x24, [sp, #0x30]
    stp x25, x26, [sp, #0x40]
    stp x27, x28, [sp, #0x50]
    mov x19, x0                       // NumDisplay scheduler
    adrp x20, DATA_PAGE
    add x20, x20, #0x140              // state block (module data)
    // Snapshot game-owned scheduler state before the native call: a game request
    // queued this frame is delivered inside 0x33983c0 and would look like ours after.
    ldrb w8, [x19, #8]
    ldrb w9, [x20, #1]
    cmp w8, #1
    ccmp w9, #0, #0, eq
    cset w28, eq
    ldrb w8, [x19, #0x6e]
    cmp w8, #1
    csinc w28, w28, wzr, ne
    ldrb w8, [x19, #0x6c]
    cmp w8, #1
    csinc w28, w28, wzr, ne
    bl reward_recolor                  // v1.1b: inspect only valid queued Rupee icons
    mov x0, x19                       // CRITICAL: original native scheduler expects x0 = scheduler!
    mcall 0x33983c0                    // native scheduler (same input as working v1.0)
    mload x8, 0x4c7e098
    ldr x24, [x8]                     // UI screen manager (may be NULL)

    bl compute_gate
    mov w21, w0
    strb w21, [x20, #3]
    ldrb w8, [x20, #4]
    cmp w8, w21
    b.eq h_gate_logged
    strb w21, [x20, #4]
    adr x0, s_gate
    mov x1, x21
    bl log_ev
h_gate_logged:

    mov x22, xzr                      // NumDisplay_00 screen
    mov x23, xzr                      // first part controller (Pa_Parts_00)
    cbz x24, h_found
    mov x0, x24
    mov w1, #0x7418
    movk w1, #0x3e73, lsl #16         // Murmur3("NumDisplay_00")
    mcall 0xfedde0                       // FindScreen<NumDisplay>
    mov x22, x0
    cbz x22, h_found
    ldr w8, [x22, #0x2c8]
    cbz w8, h_found
    ldr x8, [x22, #0x2d0]
    cbz x8, h_found
    ldr x23, [x8]
h_found:
    mov w27, #0xff                    // part layout state, 0xff = no part
    cbz x23, h_ls
    ldr x8, [x23, #0x20]
    cbz x8, h_ls
    ldrb w27, [x8, #0x3a]
h_ls:
    ldr w8, [x20, #0xc]               // cooldown tick
    cbz w8, h_cd
    sub w8, w8, #1
    str w8, [x20, #0xc]
h_cd:
    // w26 = the game owns the scheduler: a pending request we did not issue,
    // a delayed event request, or a stocked request.
    ldrb w8, [x19, #8]
    ldrb w9, [x20, #1]
    cmp w8, #1
    ccmp w9, #0, #0, eq
    cset w26, eq
    ldrb w8, [x19, #0x6e]
    cmp w8, #1
    csinc w26, w26, wzr, ne
    ldrb w8, [x19, #0x6c]
    cmp w8, #1
    csinc w26, w26, wzr, ne
    orr w26, w26, w28                 // before or after the native call

    ldrb w8, [x20]
    cbz w8, h_notowned

// ---- we own the counter ------------------------------------------------------
    cbnz w26, h_yield
    ldrb w8, [x20, #5]
    cbnz w8, h_closing
    cbz x22, h_lost
    ldrb w8, [x20, #1]
    cbz w8, h_delivered
    ldrb w9, [x19, #8]
    cbnz w9, h_owned_gate             // our request still queued
    strb wzr, [x20, #1]
    str x23, [x20, #0x18]
    mov x0, x22
    bl pane_y                         // log where a fresh counter starts
    mov x1, x0
    adr x0, s_deliv
    bl log_ev
h_delivered:
    cbz x23, h_lost
    ldr x8, [x20, #0x18]
    cmp x8, x23
    b.ne h_yield
    ldr w8, [x23, #0xd0]
    cmp w8, #1
    b.ne h_yield                      // slot now shows another item type
h_owned_gate:
    cbz w21, h_hide
    ldrb w8, [x20, #1]
    cbnz w8, h_done                   // wait for delivery before moving
    bl wallet_tier
    ldrb w8, [x20, #0x28]
    cmp w8, w0
    b.eq h_wallet_same
    str w1, [x20, #0x2c]
    adr x0, s_wallet
    bl log_ev
    b h_hide                           // next request uses upgraded icon
h_wallet_same:
    mov x0, x22
    mov w1, #1
    bl set_pane                       // no-op unless the pane is off target
    cbz w0, h_done
    strb w0, [x20, #2]
    adr x0, s_moved
    mov x1, x27
    bl log_ev
    b h_done

h_hide:
    ldrb w8, [x20, #1]
    cbnz w8, h_drop                   // request not delivered yet: let it go
    mov x0, x23
    mov w1, wzr
    mcall 0x2cdef0                       // native part close (Out animation)
    strb wzr, [x23, #0x160]           // as the native settled close does
    strb wzr, [x23, #0x161]
    mov w8, #1
    strb w8, [x20, #5]
    adr x0, s_hide
    mov x1, x27
    bl log_ev
    b h_done

h_closing:
    cbz x22, h_closed                 // screen already gone
    cmp w27, #0
    b.eq h_closed
    cmp w27, #0xff
    b.ne h_done                       // Out animation still running
h_closed:
    mov x0, x22
    mov w1, wzr
    bl set_pane                       // back to (0,0) if we moved it
    bl clear_owned
    adr x0, s_closed
    mov x1, x27
    bl log_ev
    b h_done

h_yield:
    mov x0, x22
    mov w1, wzr
    bl set_pane
    bl clear_owned
    adr x0, s_yield
    mov x1, x26
    bl log_ev
    b h_done

h_drop:
    bl clear_owned
    adr x0, s_drop
    mov x1, x27
    bl log_ev
    b h_done

h_lost:
    bl clear_owned
    ldr w8, [x20, #0x10]
    add w8, w8, #1
    str w8, [x20, #0x10]
    mov w9, #120                      // retry after ~2-4 s
    mov w10, #1800                    // back off after 5 losses
    cmp w8, #5
    csel w9, w10, w9, hs
    str w9, [x20, #0xc]
    adr x0, s_lost
    mov x1, x8
    bl log_ev
    b h_done

// ---- not owned: open when gameplay has been stable ---------------------------
h_notowned:
    cbz x22, h_notowned_gate
    mov x0, x22                       // anything we do not own shows natively:
    mov w1, wzr                       // undo our offset if a reused layout kept it
    bl set_pane
    cbz w0, h_notowned_gate
    adr x0, s_native
    mov x1, x27
    bl log_ev
h_notowned_gate:
    cbz w21, h_unstable
    ldr w8, [x20, #8]
    cmp w8, #1000
    cinc w8, w8, lo
    str w8, [x20, #8]
    cmp w8, #20                       // debounce: 20 frames of open gate
    b.lo h_done
    ldr w9, [x20, #0xc]
    cbnz w9, h_done
    cbnz w26, h_done
    ldrb w9, [x19, #8]
    cbnz w9, h_done
    cmp w27, #0
    b.eq h_open
    cmp w27, #0xff
    b.ne h_done                       // slot busy with something else
h_open:
    cbnz x22, h_issue
    mload x8, 0x4c80968
    ldr x0, [x8]                      // UI system
    cbz x0, h_done
    mov w1, #0x7418
    movk w1, #0x3e73, lsl #16
    mcall 0x3bc7230                      // OpenScreen("NumDisplay_00")
    mov x25, x0
    adr x0, s_open
    mov x1, x25
    bl log_ev
    cbz x25, h_lost_open
h_issue:
    bl wallet_tier
    strb w0, [x20, #0x28]
    str w1, [x20, #0x2c]
    adr x8, rupee_icon_name           // default: stock green icon
    cmp w0, #1
    b.ne h_icon_not_blue
    adr x8, rupee_icon_blue
h_icon_not_blue:
    cmp w0, #2
    b.ne h_icon_selected
    adr x8, rupee_icon_red
h_icon_selected:
    // The native request copies the icon name.
    sub sp, sp, #0x10
    str x8, [sp]
    mov x2, sp
    mov w0, #1                        // Rupees
    mov w1, #1                        // ordinary request
    mov w3, #RUPEE_SHOW_MAX           // 1 = current/max, 0 = current only
    mov w4, wzr                       // not an event request
    mcall 0x340c510
    add sp, sp, #0x10
    mov w8, #1
    strb w8, [x20]
    strb w8, [x20, #1]
    strb wzr, [x20, #2]
    strb wzr, [x20, #5]
    strb wzr, [x20, #6]
    adr x0, s_req
    mov x1, x22
    bl log_ev
    adr x0, s_wallet
    ldr w1, [x20, #0x2c]
    bl log_ev
    b h_done
h_lost_open:
    mov w8, #1
    strb w8, [x20]                    // count it like a lost counter
    b h_lost
h_unstable:
    str wzr, [x20, #8]

h_done:
    cbz x24, h_notify_done            // v0.7: Auto-Save / Current Location placement
    // Stage A: leave the menu icon completely native; avoid unverified menu
    // wrapper ownership and texture reload calls while testing reward sync.
    mov x0, x24
    bl notify_relocate
h_notify_done:
    mrs x8, cntpct_el0
    and x8, x8, #0x1ffffff            // ~1.07 s period at 31.25 MHz
    cmp x8, #0x100000
    b.hs h_ret
    bl sample
h_ret:
    ldp x27, x28, [sp, #0x50]
    ldp x25, x26, [sp, #0x40]
    ldp x23, x24, [sp, #0x30]
    ldp x21, x22, [sp, #0x20]
    ldp x19, x20, [sp, #0x10]
    ldp x29, x30, [sp], #0x60
    ret

// wallet_tier() -> w0 tier, w1 capacity.
wallet_tier:
    stp x29, x30, [sp, #-0x10]!
    mov x29, sp
    mcall 0xa676a0
    mov w1, w0
    mov w0, wzr
    cmp w1, #500
    b.ne wallet_not_blue
    mov w0, #1
wallet_not_blue:
    cmp w1, #1000
    b.ne wallet_done
    mov w0, #2
wallet_done:
    ldp x29, x30, [sp], #0x10
    ret

// v1.1: compare a C-string at x0 with the module literal at x1, returning
// w0=1 for an exact match. Used only with game-managed 64-byte icon strings.
icon_name_equal:
    mov w2, #0x20
name_compare_loop:
    ldrb w8, [x0], #1
    ldrb w9, [x1], #1
    cmp w8, w9
    b.ne name_not_equal
    cbz w8, name_equal
    subs w2, w2, #1
    b.ne name_compare_loop
name_not_equal:
    mov w0, wzr
    ret
name_equal:
    mov w0, #1
    ret

// x0 = original icon C-string -> w0=1 only for native green/blue/red Rupees.
// This explicitly excludes reward denominations like purple or gold.
is_wallet_rupee_icon:
    stp x29, x30, [sp, #-0x20]!
    mov x29, sp
    str x19, [sp, #0x10]
    mov x19, x0
    adr x1, rupee_icon_name
    bl icon_name_equal
    cbnz w0, iwri_yes
    mov x0, x19
    adr x1, rupee_icon_blue
    bl icon_name_equal
    cbnz w0, iwri_yes
    mov x0, x19
    adr x1, rupee_icon_red
    bl icon_name_equal
iwri_yes:
    ldr x19, [sp, #0x10]
    ldp x29, x30, [sp], #0x20
    ret

// Returns x0 -> our selected literal for capacity 200/500/1000.
// Callee-saved registers are preserved by wallet_tier and this routine.
wallet_icon:
    stp x29, x30, [sp, #-0x10]!
    mov x29, sp
    bl wallet_tier
    adr x8, rupee_icon_name
    cmp w0, #1
    b.ne wi_not_blue
    adr x8, rupee_icon_blue
wi_not_blue:
    cmp w0, #2
    b.ne wi_done
    adr x8, rupee_icon_red
wi_done:
    mov x0, x8
    ldp x29, x30, [sp], #0x10
    ret

// Called before the original scheduler. Only changes the native in-place
// pending icon name if (a) the request is actually queued, (b) it is of type
// Rupee, (c) storage is the game's owned 64-byte string buffer and (d) the
// existing resource is one of the three expected wallet Rupee names. This
// leaves all non-Rupee prizes and normal event scheduling untouched.
reward_recolor:
    stp x29, x30, [sp, #-0x20]!
    mov x29, sp
    stp x19, x20, [sp, #0x10]
    // Do not modify pending requests owned by this always-on module.
    ldrb w8, [x20, #1]
    cbnz w8, rr_done
    ldrb w8, [x19, #8]
    cmp w8, #1
    b.ne rr_done
    ldr w8, [x19]
    cmp w8, #1
    b.ne rr_done
    ldr x8, [x19, #0x10]
    add x9, x19, #0x1c
    cmp x8, x9
    b.ne rr_done
    ldr w8, [x19, #0x18]
    cmp w8, #0x40
    b.ne rr_done
    mov x0, x9
    bl is_wallet_rupee_icon
    cbz w0, rr_done
    bl wallet_icon
    mov x20, x0                      // module-owned immutable string
    add x0, x19, #0x1c
    mov x1, x20
    bl icon_name_equal
    cbnz w0, rr_done                // already uses the wallet tier
    mov x8, x20
    add x9, x19, #0x1c
    mov w10, #0x20                   // names < 32 bytes, capacity=64
rr_copy:
    ldrb w11, [x8], #1
    strb w11, [x9], #1
    cbz w11, rr_done
    subs w10, w10, #1
    b.ne rr_copy
rr_done:
    ldp x19, x20, [sp, #0x10]
    ldp x29, x30, [sp], #0x20
    ret

// v1.1b Stage A deliberately excludes menu_recolor. Native pause-menu
// icon stays unchanged; it will be developed as a separate, later milestone.

// Hook 2: the native settled close of a part is about to run (x19 = part).
// Defer it only for our own Rupee part while gameplay is shown.
v5_hook2:
    ldr w8, [x19, #0xd0]
    cmp w8, #1
    b.ne h2_normal
    adrp x9, DATA_PAGE
    add x9, x9, #0x140
    ldrb w8, [x9]
    cbz w8, h2_normal
    ldrb w8, [x9, #1]
    cbnz w8, h2_normal
    ldrb w8, [x9, #5]
    cbnz w8, h2_normal
    ldrb w8, [x9, #3]
    cbz w8, h2_normal
    ldr x8, [x9, #0x18]
    cmp x8, x19
    b.ne h2_normal
    ldrb w8, [x9, #6]
    cbnz w8, h2_defer
    mov w8, #1
    strb w8, [x9, #6]
    adr x0, s_defer
    mov x1, x19
    bl log_ev
h2_defer:
    mjump 0x33c3ba4
h2_normal:
    mov x0, x19
    mjump 0x33c3b84

// w0 = 1 when the gameplay HUD may show. Reads x24 (screen manager).
compute_gate:
    stp x29, x30, [sp, #-0x20]!
    mov x29, sp
    stp x19, x20, [sp, #0x10]
    mov w19, wzr
    mload x8, 0x4c7e090
    ldr x20, [x8]
    cbz x20, cg_done
    ldr w8, [x20, #0xb8]
    tbnz w8, #14, cg_done
    mov x0, x20
    mov w1, wzr
    mcall 0xbcc100
    tbnz w0, #0, cg_done
    cbz x24, cg_done
    mov x0, x24
    mov w1, #0x1c3c
    movk w1, #0x5c7f, lsl #16         // Murmur3("PlayerStatus_00")
    mcall 0x837240                       // typed FindScreen<PlayerStatus>
    cbz x0, cg_done
    mov x20, x0
    ldrb w8, [x20, #0x1a8]
    tbz w8, #0, cg_done
    mov x0, x20
    mcall 0xa687f0
    and w19, w0, #1
cg_done:
    mov w0, w19
    ldp x19, x20, [sp, #0x10]
    ldp x29, x30, [sp], #0x20
    ret

// set_pane(x0 = NumDisplay screen, w1 = 1 apply target / 0 restore).
// Apply: move N_NumDisplayFirst_00 to (0, -1160) unless it is already there.
// Target: lower-left corner at scale 0.85. Child panes scale toward this pane's
// origin, so translate = wanted position - 0.85 * content offset: (-2782, -1714) puts
// the plate's left edge at x -1754 (the hearts' left margin) and its centre at y -925
// (the minimap's bottom margin), inside the 16:9 HUD area that Ultrawide keeps.
// Earlier in-game checks: (0,-1160) above the minimap; (-640,-1724) left of it.
// With Edge-to-Edge active (registered edge_shift slot, f32) the hearts move `shift`
// units left and NumDisplay's root `shift` right, so X becomes -2782 - 2 * shift.
// Restore: put it back to (0, 0) at scale 1 only if it is at our target.
// Returns w0 = 1 when the pane was changed.
set_pane:
    stp x29, x30, [sp, #-0x20]!
    mov x29, sp
    stp x19, x20, [sp, #0x10]
    mov w20, w1
    mov w19, wzr
    cbz x0, sp_done
    ldr x0, [x0, #0x28]
    cbz x0, sp_done
    adr x1, first_pane_name
    mcall 0x43e1e0
    cbz x0, sp_done
    ldr w8, [x0, #0x6c]
    ldr w9, [x0, #0x70]
    movz w11, #0xc52d, lsl #16        // target X -2782.0f
    movk w11, #0xe000
    mload32 w12, x12, SLOT_EDGE_SHIFT // Edge-to-Edge shift (f32 bits, 0 = inactive)
    fmov s2, w11
    fmov s3, w12
    fadd s3, s3, s3                   // hearts move left by shift, NumDisplay root right by shift
    fsub s2, s2, s3
    fmov w11, s2                      // X = -2782 - 2 * shift (unchanged bits when shift = 0)
    movz w10, #0xc4d6, lsl #16        // target Y -1714.0f
    movk w10, #0x4000
    cmp w8, w11
    ccmp w9, w10, #0, eq
    cset w13, eq                      // translate already at our target
    cbz w20, sp_restore
    movz w14, #0x3f59, lsl #16        // scale 0.85f
    movk w14, #0x999a
    ldr w12, [x0, #0x60]
    cmp w12, w14
    ccmp w13, #1, #0, eq
    b.eq sp_done
    str w14, [x0, #0x60]              // pane scale X/Y (read by GetScale 0x20a390)
    str w14, [x0, #0x64]
    fmov s0, w11
    fmov s1, w10
    b sp_set                          // translate change marks the pane dirty
sp_restore:
    cbz w13, sp_done
    movz w14, #0x3f80, lsl #16        // scale 1.0f
    str w14, [x0, #0x60]
    str w14, [x0, #0x64]
    fmov s0, wzr
    fmov s1, wzr
sp_set:
    mcall 0x20a3e0
    mov w19, #1
sp_done:
    mov w0, w19
    ldp x19, x20, [sp, #0x10]
    ldp x29, x30, [sp], #0x20
    ret

// pane_y(x0 = NumDisplay screen) -> w0 = translate Y bits of N_NumDisplayFirst_00
// (0xffffffff when unavailable).
pane_y:
    stp x29, x30, [sp, #-0x10]!
    mov x29, sp
    mov w8, #-1
    cbz x0, py_done
    ldr x0, [x0, #0x28]
    cbz x0, py_fail
    adr x1, first_pane_name
    mcall 0x43e1e0
    cbz x0, py_fail
    ldr w0, [x0, #0x70]
    b py_ret
py_fail:
    mov w0, #-1
    b py_ret
py_done:
    mov w0, w8
py_ret:
    ldp x29, x30, [sp], #0x10
    ret

clear_owned:
    strb wzr, [x20]
    strb wzr, [x20, #1]
    strb wzr, [x20, #2]
    strb wzr, [x20, #5]
    strb wzr, [x20, #6]
    str wzr, [x20, #8]
    str xzr, [x20, #0x18]
    ret

// log_ev(x0 = event literal, x1 = value): "[rupee] <event> <8 hex digits>".
log_ev:
    sub sp, sp, #0x60
    stp x29, x30, [sp, #0x50]
    add x29, sp, #0x50
    mov x13, x0
    mov x14, x1
    mov x15, sp
    adr x0, s_tag
    bl put_lit
    mov x0, x13
    bl put_lit
    mov x0, x14
    mov w1, #8
    bl put_hex
    mov x0, sp
    sub x1, x15, x0
    svc #0x27
    ldp x29, x30, [sp, #0x50]
    add sp, sp, #0x60
    ret

// sample: one state line, read from the caller's x19-x27.
sample:
    sub sp, sp, #0xa0
    stp x29, x30, [sp, #0x90]
    add x29, sp, #0x90
    mov x15, sp
    adr x0, s_sample
    bl put_lit
    ldr w0, [x20]                     // owned | req<<8 | moved<<16 | gate<<24
    mov w1, #8
    bl put_hex
    adr x0, s_cl
    bl put_lit
    ldrb w0, [x20, #5]
    mov w1, #1
    bl put_hex
    adr x0, s_cd
    bl put_lit
    ldr w0, [x20, #0xc]
    mov w1, #4
    bl put_hex
    adr x0, s_nd
    bl put_lit
    mov x0, x22
    mov w1, #10
    bl put_hex
    adr x0, s_ty
    bl put_lit
    mov w0, #0xff
    cbz x23, sm_ty
    ldr w0, [x23, #0xd0]
sm_ty:
    mov w1, #2
    bl put_hex
    adr x0, s_ls
    bl put_lit
    mov w0, w27
    mov w1, #2
    bl put_hex
    adr x0, s_ss
    bl put_lit
    mov w0, wzr
    cbz x22, sm_ss
    ldrb w0, [x22, #0x1a5]            // screen state bytes +0x1a5, +0x1a6
    ldrb w8, [x22, #0x1a6]
    bfi w0, w8, #8, #8
sm_ss:
    mov w1, #4
    bl put_hex
    adr x0, s_q
    bl put_lit
    ldrb w0, [x19, #8]
    ldrb w8, [x19, #0x6c]
    bfi w0, w8, #8, #8
    ldrb w8, [x19, #0x6e]
    bfi w0, w8, #16, #8
    mov w1, #6
    bl put_hex
    mov x0, sp
    sub x1, x15, x0
    svc #0x27
    ldp x29, x30, [sp, #0x90]
    add sp, sp, #0xa0
    ret

// Leaf helpers; x15 is the line cursor.
put_lit:
    ldrb w9, [x0], #1
    cbz w9, put_lit_done
    strb w9, [x15], #1
    b put_lit
put_lit_done:
    ret

put_hex:
    sub w1, w1, #1
    lsl w10, w1, #2
    lsr x9, x0, x10
    and w9, w9, #0xf
    add w11, w9, #0x30
    add w12, w9, #0x57
    cmp w9, #10
    csel w9, w11, w12, lo
    strb w9, [x15], #1
    cbnz w1, put_hex
    ret

first_pane_name:
    .asciz "N_NumDisplayFirst_00"
rupee_icon_name:
    .asciz "Obj_Rupee_Green"
rupee_icon_blue:
    .asciz "Obj_Rupee_Blue"
rupee_icon_red:
    .asciz "Obj_Rupee_Red"
s_tag:    .asciz "[rupee] "
s_gate:   .asciz "gate "
s_open:   .asciz "open "
s_req:    .asciz "request "
s_wallet: .asciz "wallet max="
s_deliv:  .asciz "deliv y="
s_native: .asciz "native ls="
s_moved:  .asciz "moved ls="
s_hide:   .asciz "hide ls="
s_closed: .asciz "closed ls="
s_yield:  .asciz "yield game="
s_drop:   .asciz "drop ls="
s_lost:   .asciz "lost n="
s_defer:  .asciz "defer "
s_sample: .asciz "[rupee] s st="
s_cl:     .asciz " cl="
s_cd:     .asciz " cd="
s_nd:     .asciz " nd="
s_ty:     .asciz " ty="
s_ls:     .asciz " ls="
s_ss:     .asciz " ss="
s_q:      .asciz " q="
    .balign 4
