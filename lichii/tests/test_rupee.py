"""Frame-by-frame tests for the Always-On Rupee Counter module, both variants.

Same game model and scenarios as the v0.5-v0.7 tests (Hyrule Toolkit - Persistent
Rupee HUD/test_v05.py), driven through the real hook sites: the test starts at
main+0x340A4C0 / main+0x33C3B80, so the hook word, the bridge, the registered slot
and the module handler are all on the path.
"""

import unittest
from struct import pack, unpack_from

from harness import (BASE, CALLEE_SAVED, RAM, REGISTRY, STACK, A, H, Machine, bits, hook,
                     owned_slots, package_module, slot)

SCHED, SCREEN, PART, LAYOUT, PANE, PS, HUD, PARTS, UISYS, OTHER, MGR = (
    RAM + i * 0x1000 for i in range(1, 12))
ND_HASH, PS_HASH = 0x3E737418, 0x5C7F1C3C
TARGET_X = 0xC52DE000                     # -2782.0f
TARGET_Y = 0xC4D64000                     # -1714.0f
SCALE = 0x3F59999A                        # 0.85f
ONE = 0x3F800000
HOOK1 = hook("rupee", "scheduler")
HOOK2 = hook("rupee", "settled_close")


class Game:
    def __init__(self):
        self.screen = False      # NumDisplay_00 exists
        self.ev = 0              # 0xbcc100: event/dialogue active
        self.op = 1              # 0xa687f0(PlayerStatus): HUD screen open
        self.closing_frames = 0  # Out animation length left
        self.destroy_idle = True # scheduler unloads an idle screen outside events


class RupeeBase:
    PACKAGE = None
    SHOW_MAX = None

    def setUp(self, load_module=True):
        m = self.m = Machine()
        self.calls, self.notify_lookups = [], []
        self.game = Game()
        m.install("rupee")
        for offset, handler in (
                (0x33983C0, self.n_scheduler), (0xFEDDE0, self.n_find_numdisplay),
                (0xBAE240, self.n_notify), (0xBAD700, self.n_notify),
                (0x837240, self.n_find_ps), (0xA687F0, self.n_open), (0xBCC100, self.n_event),
                (0x3BC7230, self.n_open_screen), (0x340C510, self.n_request),
                (0x2CDEF0, self.n_part_close), (0x43E1E0, self.n_find_pane),
                (0x20A3E0, self.n_set_translate),
                (0x33C3B84, self.n_close_normal), (0x33C3BA4, self.n_close_deferred)):
            m.native(offset, handler)
        # GOT slots -> globals -> objects
        m.q(BASE + 0x4C7E098, RAM + 0x10); m.q(RAM + 0x10, MGR)
        m.q(BASE + 0x4C7E090, RAM + 0x20); m.q(RAM + 0x20, HUD)
        m.q(BASE + 0x4C80968, RAM + 0x30); m.q(RAM + 0x30, UISYS)
        m.u8(PS + 0x1A8, 1)
        m.q(SCREEN + 0x28, LAYOUT)
        m.u32(SCREEN + 0x2C8, 1)
        m.q(SCREEN + 0x2D0, PARTS)
        m.q(PARTS, PART)
        m.q(PART + 0x20, LAYOUT)
        self.module = None
        if load_module:
            self.module = m.load(package_module(self.PACKAGE))
            self.assertEqual(m.init(self.module), ["[rupee] module ready\n"])
            self.state = self.module + 0x2000 + 0x140
            # keep the 1 Hz sampler quiet: the instruction after `mrs x8, cntpct_el0`
            text = m.read(self.module, 0x1000)
            at = next(i for i in range(0, 0x1000, 4)
                      if unpack_from("<I", text, i)[0] == 0xD53BE028)
            m.natives[self.module + at + 4] = self.quiet_sampler

    def quiet_sampler(self, m):
        m.reg(8, 0x100000)
        return "stop"                    # not a call: just continue

    # ---- model of the native side ---------------------------------------------
    def part_type(self, value=None):
        return self.m.u32(PART + 0xD0, value)

    def ls(self, value=None):
        return self.m.u8(LAYOUT + 0x3A, value)

    def scale(self):
        return self.m.u32(PANE + 0x60), self.m.u32(PANE + 0x64)

    def pane(self):
        return self.m.u32(PANE + 0x6C), self.m.u32(PANE + 0x70)

    def game_request(self, kind=1):
        self.m.u32(SCHED, kind)
        self.m.u8(SCHED + 8, 1)

    def n_scheduler(self, m):
        self.assertEqual(m.reg(0), SCHED)
        g = self.game
        self.calls_native = getattr(self, "calls_native", 0) + 1
        if g.closing_frames:
            g.closing_frames -= 1
            if not g.closing_frames:
                self.ls(0)
        if g.screen and m.u8(SCHED + 8):
            self.part_type(m.u32(SCHED))
            self.ls(2)
            m.u8(SCHED + 8, 0)
        if (g.destroy_idle and g.screen and not g.ev and self.ls() == 0
                and not m.u8(SCHED + 8)):
            g.screen = False
            self.calls.append("native-destroy")

    def n_find_numdisplay(self, m):
        return SCREEN if (m.reg(1) & 0xFFFFFFFF) == ND_HASH and self.game.screen else 0

    def n_notify(self, m):
        self.assertEqual(m.reg(0), MGR)
        self.notify_lookups.append(m.cpu.reg_read(A.UC_ARM64_REG_PC) - BASE)
        return 0

    def n_find_ps(self, m):
        return PS if (m.reg(1) & 0xFFFFFFFF) == PS_HASH else 0

    def n_open(self, m):
        self.assertEqual(m.reg(0), PS)
        return self.game.op

    def n_event(self, m):
        self.assertEqual((m.reg(0), m.reg(1) & 1), (HUD, 0))
        return self.game.ev

    def n_open_screen(self, m):
        self.assertEqual((m.reg(0), m.reg(1) & 0xFFFFFFFF), (UISYS, ND_HASH))
        self.game.screen = True
        self.part_type(0)
        self.ls(0)
        m.write(PANE + 0x60, pack("<IIII", ONE, ONE, 0, 0))   # fresh layout
        self.calls.append("open-screen")
        return SCREEN

    def n_request(self, m):
        name = m.q(m.reg(2))
        self.assertEqual(m.read(name, 16), b"Obj_Rupee_Green" + bytes(1))
        self.assertEqual((m.reg(0) & 0xFF, m.reg(1) & 0xFF, m.reg(3) & 0xFF, m.reg(4) & 0xFF),
                         (1, 1, self.SHOW_MAX, 0))
        m.u32(SCHED, 1)
        m.u8(SCHED + 8, 1)
        self.calls.append("request")

    def n_part_close(self, m):
        self.assertEqual((m.reg(0), m.reg(1) & 1), (PART, 0))
        self.ls(3)
        self.game.closing_frames = 3
        self.calls.append("part-close")

    def n_find_pane(self, m):
        self.assertEqual(m.reg(0), LAYOUT)
        self.assertEqual(m.read(m.reg(1), 21), b"N_NumDisplayFirst_00" + bytes(1))
        return PANE

    def n_set_translate(self, m):
        self.assertEqual(m.reg(0), PANE)
        m.write(PANE + 0x6C, pack("<II", m.sreg(0), m.sreg(1)))
        self.calls.append(("set", m.sreg(0), m.sreg(1)))

    def n_close_normal(self, m):
        self.assertEqual(m.reg(0), m.reg(19))            # the replayed `mov x0, x19`
        self.calls.append("close-normal")
        m.cpu.emu_stop()
        return "stop"

    def n_close_deferred(self, m):
        self.calls.append("close-deferred")
        m.cpu.emu_stop()
        return "stop"

    # ---- drivers --------------------------------------------------------------
    def frame(self, n=1):
        m = self.m
        for _ in range(n):
            for r in CALLEE_SAVED:
                m.cpu.reg_write(r, 0x1000 + r)
            before = len(self.notify_lookups)
            pc = m.call(HOOK1, until=HOOK1 + 4, x0=SCHED)
            self.assertEqual(pc, HOOK1 + 4)
            self.assertEqual(m.cpu.reg_read(A.UC_ARM64_REG_SP), STACK)
            for r in CALLEE_SAVED[:-1]:                  # x30 is the call's own LR
                self.assertEqual(m.cpu.reg_read(r), 0x1000 + r)
            if self.module:                              # one notify pass per frame
                self.assertEqual(self.notify_lookups[before:], [0xBAE240, 0xBAD700])

    def hook2(self, part):
        m = self.m
        m.call(HOOK2, count=5000, x19=part, x20=0x2020)
        self.assertEqual((m.reg(19), m.reg(20)), (part, 0x2020))
        return self.calls.pop()

    def show_counter(self):
        self.frame(19)
        self.assertEqual(self.calls, [])
        self.frame(1)                                    # debounce reached
        self.assertEqual(self.calls, ["open-screen", "request"])
        self.frame(1)                                    # delivered, then moved
        self.assertEqual(self.calls[-1], ("set", TARGET_X, TARGET_Y))
        self.calls.clear()

    def owned(self):
        return self.m.u8(self.state)

    # ---- tests ----------------------------------------------------------------
    def test_module_writes_main_only_at_its_slots(self):
        self.show_counter()
        self.game.op = 0
        self.frame(10)
        self.assertEqual(self.m.main_write_ranges(), owned_slots("rupee"))

    def test_without_module_hooks_are_vanilla(self):
        self.setUp(load_module=False)
        self.frame(30)
        self.assertEqual((self.calls, self.calls_native), ([], 30))
        self.assertEqual(self.hook2(PART), "close-normal")
        self.assertEqual(self.m.main_write_ranges(), [])

    def test_wrong_hook_word_means_no_handlers(self):
        m = Machine()
        m.install("rupee")
        m.u32(HOOK1, 0x97FE37C0)                         # the original instruction: IPS missing
        base = m.load(package_module(self.PACKAGE))
        self.assertEqual(m.init(base), ["[rupee] bridge unavailable\n"])
        self.assertEqual((m.q(slot("rupee_sched")), m.q(slot("rupee_close"))), (0, 0))

    def test_occupied_slot_is_not_overwritten(self):
        m = Machine()
        m.install("rupee")
        m.q(slot("rupee_close"), 0x1234)                 # a second copy / foreign writer
        base = m.load(package_module(self.PACKAGE))
        self.assertEqual(m.init(base), ["[rupee] bridge unavailable\n"])
        self.assertEqual((m.q(slot("rupee_sched")), m.q(slot("rupee_close"))), (0, 0x1234))

    def test_follows_edge_to_edge_shift(self):
        for shift in (660.0, 640.0, 1920.0):
            self.setUp()
            self.m.u32(slot("edge_shift"), bits(shift))
            self.frame(20)
            self.frame(1)
            self.assertEqual(self.calls[-1], ("set", bits(-2782.0 - 2 * shift), TARGET_Y))
            self.calls.clear()
            self.frame(100)
            self.assertEqual(self.calls, [])
            self.game.op = 0
            self.frame(5)
            self.assertEqual(self.owned(), 0)

    def test_creates_native_counter_and_moves_it_once(self):
        self.show_counter()
        self.assertEqual((self.part_type(), self.ls(), self.pane()), (1, 2, (TARGET_X, TARGET_Y)))
        self.assertEqual(self.scale(), (SCALE, SCALE))
        self.frame(200)
        self.assertEqual(self.calls, [])

    def test_no_counter_while_gate_closed(self):
        self.game.op = 0
        self.frame(100)
        self.assertEqual(self.calls, [])
        self.game.op, self.game.ev = 1, 1
        self.frame(100)
        self.assertEqual(self.calls, [])

    def test_menu_hides_with_native_close_then_reopens(self):
        self.show_counter()
        self.game.op = 0
        self.frame(1)
        self.assertEqual(self.calls, ["part-close"])
        self.frame(10)
        self.assertEqual(self.owned(), 0)
        self.calls.clear()
        self.game.op = 1
        self.frame(19)
        self.assertEqual(self.calls, [])
        self.frame(2)
        self.assertIn("request", self.calls)
        self.assertEqual(self.pane(), (TARGET_X, TARGET_Y))

    def test_menu_close_restores_pane_when_screen_survives(self):
        self.game.destroy_idle = False
        self.show_counter()
        self.game.op = 0
        self.frame(10)
        self.assertEqual(self.pane(), (0, 0))
        self.assertEqual(self.scale(), (ONE, ONE))
        self.assertEqual(self.owned(), 0)

    def test_event_with_game_request_yields_immediately(self):
        self.show_counter()
        self.game.ev = 1
        self.game_request(1)
        self.frame(1)
        self.assertEqual(self.owned(), 0)
        self.assertEqual(self.pane(), (0, 0))
        self.assertNotIn("part-close", self.calls)

    def test_other_item_type_in_slot_yields(self):
        self.show_counter()
        self.part_type(3)
        self.frame(1)
        self.assertEqual(self.owned(), 0)
        self.assertEqual(self.pane(), (0, 0))

    def test_busy_slot_is_not_requested(self):
        self.game.screen = True
        self.game.destroy_idle = False
        self.part_type(3)
        self.ls(2)
        self.frame(60)
        self.assertNotIn("request", self.calls)

    def test_hook2_defers_only_our_part_in_gameplay(self):
        self.show_counter()
        self.assertEqual(self.hook2(PART), "close-deferred")
        self.assertEqual(self.hook2(OTHER), "close-normal")
        self.game.op = 0
        self.frame(1)                                    # gate closed -> closing
        self.assertEqual(self.hook2(PART), "close-normal")

    def test_hook2_vanilla_when_not_owned(self):
        self.part_type(1)
        self.assertEqual(self.hook2(PART), "close-normal")


class CurrentOnly(RupeeBase, unittest.TestCase):
    PACKAGE, SHOW_MAX = "rupee-current-only", 0


class CurrentAndMax(RupeeBase, unittest.TestCase):
    PACKAGE, SHOW_MAX = "rupee-current-max", 1


class Variants(unittest.TestCase):
    def test_variants_differ_in_one_instruction(self):
        a = bytes(__import__("harness").mods.module_text(REGISTRY, "rupee-current-only"))
        b = bytes(__import__("harness").mods.module_text(REGISTRY, "rupee-current-max"))
        diff = [i for i in range(0, len(a), 4) if a[i:i + 4] != b[i:i + 4]]
        self.assertEqual((len(a), len(diff)), (len(b), 1))
        words = [unpack_from("<I", t, diff[0])[0] for t in (a, b)]
        self.assertEqual(words, [0x52800003, 0x52800023])   # mov w3, #0 / mov w3, #1


if __name__ == "__main__":
    unittest.main()
