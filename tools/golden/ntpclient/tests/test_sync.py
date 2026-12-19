import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sync  # noqa: E402
from sync import Selected, State  # noqa: E402

REFS = [0xC0000263, 0xB70A6091, 0x11111111, 0x22222222]
NOW = 5000 << 32


def sel(**kw):
    base = dict(valid=True, peer=0, jitter=0, stratum=1, root_delay=0x333, root_disp=0x666,
                delay=0x0000_0000_0123_4567, disp=0x0000_0000_0010_0000, t4=NOW)
    base.update(kw)
    return Selected(**base)


class SyncTest(unittest.TestCase):
    def test_helpers(self):
        self.assertEqual(sync.ceil16(0), 0)
        self.assertEqual(sync.ceil16(1), 1)
        self.assertEqual(sync.ceil16(0x10000), 1)
        self.assertEqual(sync.ceil16(0x10001), 2)
        self.assertEqual(sync.sat32(1 << 40), 0xFFFFFFFF)
        self.assertEqual(sync.prec_floor(0xE8), 1 << 8)       # -24
        self.assertEqual(sync.prec_floor(0xE0), 1)            # -32
        self.assertEqual(sync.prec_floor(0xDF), 1)            # -33
        self.assertEqual(sync.prec_floor(0xFF), 1 << 31)      # -1
        self.assertEqual(sync.prec_floor(0), 1 << 32)

    def test_synced_stratum_and_refid(self):
        st = sync.pop(State(), sel(stratum=1, peer=1), NOW)
        out, _ = sync.outputs(st, NOW, True, 0xE8, REFS)
        self.assertTrue(out.synced)
        self.assertEqual((out.stratum, out.leap, out.ref_id, out.ref_ts), (2, 0, REFS[1], NOW))

    def test_leap_warning_window(self):
        for boundary in (3644697600, 4044470400, 1963904, 2021563904, 2147794304):
            for warning in (1, 2):
                for seconds, expected in ((boundary - 86401, 0), (boundary - 86400, warning),
                                          (boundary - 1, warning), (boundary, 0)):
                    now = seconds << 32
                    state = sync.pop(State(), sel(leap=warning, t4=now), now)
                    out, _ = sync.outputs(state, now, True, 0xE8, REFS)
                    self.assertEqual(out.leap, expected)

    def test_ref_ts_rounded_down_to_the_second(self):
        # F10: the published reference timestamp has no fraction.
        for frac in (0, 1, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 0x12345678):
            now = NOW + (77 << 32) + frac
            st = sync.pop(State(), sel(), now)
            out, held = sync.outputs(st, now, True, 0xE8, REFS)
            self.assertEqual(out.ref_ts, now & ~0xFFFFFFFF)
            self.assertEqual(held.ref_ts, out.ref_ts)

    def test_unusable_selected(self):
        st = sync.pop(State(), sel(), NOW)
        for bad in (sel(valid=False), sel(stratum=15), sel(stratum=16), sel(stratum=0)):
            st2 = sync.pop(st, bad, NOW + 1)
            out, _ = sync.outputs(st2, NOW + 1, True, 0xE8, REFS)
            self.assertFalse(out.synced)
            self.assertEqual((out.stratum, out.leap), (16, 3))
        out, _ = sync.outputs(sync.pop(State(), sel(stratum=14), NOW), NOW, True, 0xE8, REFS)
        self.assertEqual(out.stratum, 15)

    def test_timeout_and_servo(self):
        st = sync.pop(State(), sel(), NOW)
        edge = NOW + sync.SYNC_TIMEOUT_Q32
        self.assertTrue(sync.outputs(st, edge, True, 0xE8, REFS)[0].synced)
        self.assertFalse(sync.outputs(st, edge + 1, True, 0xE8, REFS)[0].synced)
        self.assertFalse(sync.outputs(st, NOW, False, 0xE8, REFS)[0].synced)

    def test_empty_selection_grace_is_bounded_and_keeps_reference(self):
        st = sync.pop(State(), sel(), NOW)
        st = sync.pop(st, sync.Selected(), NOW, now=NOW+1)
        deadline = NOW + 1 + sync.SELECTION_GRACE_Q32
        self.assertTrue(sync.outputs(st, deadline-1, True, 0xE8, REFS)[0].synced)
        st = sync.pop(st, sync.Selected(), NOW, now=deadline-1)
        self.assertFalse(sync.outputs(st, deadline, True, 0xE8, REFS)[0].synced)
        self.assertFalse(sync.outputs(st, NOW+2, False, 0xE8, REFS)[0].synced)

    def test_dispersion_refresh_is_not_a_correction(self):
        st = sync.pop(State(), sel(), NOW)
        first, st = sync.outputs(st, NOW, True, 0xE8, REFS)
        st = sync.pop(st, sel(disp=1 << 25), corrected_at=NOW)
        later, st = sync.outputs(st, NOW + (16 << 32), True, 0xE8, REFS)
        self.assertGreater(later.root_disp, first.root_disp)
        self.assertEqual(later.ref_ts, first.ref_ts)
        self.assertFalse(sync.fresh(st, NOW + sync.SYNC_TIMEOUT_Q32 + 1))

    def test_timeout_and_age_across_era(self):
        start = (1 << 64) - (2 << 32)
        st = sync.pop(State(), sel(t4=start), start)
        edge = (start + sync.SYNC_TIMEOUT_Q32) & sync.M64
        self.assertTrue(sync.fresh(st, edge))
        self.assertFalse(sync.fresh(st, edge + 1))
        self.assertEqual(sync.elapsed(8 << 32, start), 10 << 32)
        self.assertEqual(sync.elapsed(start, 8 << 32), 0)

    def test_dispersion_growth_literals(self):
        # Literals reused by rtl/tests/sync_state.rs.
        s = sel(jitter=0x0000_0000_0020_0000, t4=NOW)
        st = sync.pop(State(), s, NOW)
        self.assertEqual(sync.root_delay_of(s), 0x333 + 0x124)
        d0 = sync.root_disp_of(s, NOW, 0xE8)
        d1 = sync.root_disp_of(s, NOW + (100 << 32), 0xE8)
        d2 = sync.root_disp_of(s, NOW + (1000 << 32), 0xE8)
        self.assertEqual((d0, d1, d2), (1966, 2064, 2949))
        self.assertGreater(d1, d0)
        del st

    def test_minimum_is_local_and_ages_before_wire_rounding(self):
        x = sel(root_disp=1000, disp=0, jitter=0)
        self.assertEqual(sync.root_disp_of(x, NOW, 0xE8), 1328)
        self.assertEqual(sync.root_disp_of(x, NOW + (100 << 32), 0xE8), 1426)

    def test_combined_offset_is_a_magnitude_including_the_signed_minimum(self):
        for theta in (1 << 25, -(1 << 25), (1 << 64) - (1 << 25)):
            x = sel(offset=theta, disp=65535, jitter=1, root_disp=11)
            self.assertEqual(sync.root_disp_of(x, NOW, 0xE0), 11 + 512 + 1)
        for theta in (-(1 << 63), 1 << 63):
            self.assertEqual(sync.root_disp_of(sel(offset=theta), NOW, 0xE8), 0xFFFFFFFF)

    def test_saturation(self):
        s = sel(root_disp=0xFFFFFFF0, disp=1 << 40)
        self.assertEqual(sync.root_disp_of(s, NOW, 0xE8), 0xFFFFFFFF)
        s = sel(root_delay=0xFFFFFFFF, delay=1 << 32)
        self.assertEqual(sync.root_delay_of(s), 0xFFFF)

    def test_held_values_when_unsynchronised(self):
        st = sync.pop(State(), sel(peer=1), NOW)
        out, st = sync.outputs(st, NOW, True, 0xE8, REFS)
        out2, _ = sync.outputs(st, NOW, False, 0xE8, REFS)
        self.assertEqual((out2.ref_id, out2.ref_ts, out2.root_delay, out2.root_disp),
                         (out.ref_id, out.ref_ts, out.root_delay, out.root_disp))


if __name__ == "__main__":
    unittest.main()
