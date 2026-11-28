"""Static regression checks for the v1.1 scheduler argument corruption.

These are not emulator/runtime tests.
"""
import unittest
from pathlib import Path

SRC=(Path(__file__).resolve().parents[1]/'src/rupee/rupee.s').read_text()

class RewardBootRegression(unittest.TestCase):
    def test_scheduler_argument_restored(self):
        window=SRC[SRC.index('v5_hook1:'):SRC.index('h_gate_logged:')]
        self.assertIn('bl reward_recolor',window)
        self.assertRegex(window,r'bl reward_recolor[^\n]*\n\s*mov x0, x19[^\n]*\n\s*mcall 0x33983c0')
    def test_menu_path_not_executed(self):
        self.assertNotIn('bl menu_recolor',SRC)
        self.assertNotIn('menu_recolor:',SRC)
        self.assertNotIn('mcall 0xa73920',SRC)
    def test_recolor_does_not_modify_our_pending_request(self):
        code=SRC[SRC.index('reward_recolor:'):SRC.index('// v1.1b Stage A deliberately excludes')]
        self.assertIn('ldrb w8, [x20, #1]\n    cbnz w8, rr_done',code)
        self.assertIn('cmp w8, #0x40',code)
        self.assertIn('bl is_wallet_rupee_icon',code)
    def test_original_wallet_tiers_and_controls(self):
        for symbol in ('Obj_Rupee_Green','Obj_Rupee_Blue','Obj_Rupee_Red','cmp w1, #500','cmp w1, #1000','bl notify_relocate'):
            self.assertIn(symbol,SRC)
    def test_original_main_hooks_preserved(self):
        self.assertIn('need_word HOOK_RUPEE_SCHEDULER_LO',SRC)
        self.assertIn('need_word HOOK_RUPEE_SETTLED_CLOSE_LO',SRC)

if __name__=='__main__':unittest.main()
