# Every identifier in this file is invented for the test.  privacy-scan: allow-file
import time
import unittest

from ios_update_helper.safety.guards import (ActionKind, ConfirmationGate, PlannedAction, SafetyError, ask_cli,
                                             check_restore_args)

ACTION = PlannedAction(ActionKind.DEVICE_CHANGE, "Update", "details", reversible=False)
BASE = ["-i", "C:/fw/a.ipsw", "--ecid", "0x1234"]


class AllowlistTest(unittest.TestCase):
    def test_valid_arguments_get_no_erase(self):
        out = check_restore_args([*BASE, "-v"])
        self.assertEqual(out[-1], "--no-erase")
        self.assertEqual(check_restore_args([*BASE, "--no-erase"]).count("--no-erase"), 1)
        self.assertIn("--ipsw", check_restore_args(["--ipsw=C:/fw/a.ipsw", "--ecid=1234"]))

    def test_destructive_and_unknown_options_are_refused(self):
        for bad in ("--erase", "--dfu", "--ignore-fdr", "--beta", "--manual", "--variant", "--tss-batch",
                    "--exclusive-usb", "--ipsw-dir", "--tss", "--erase=1", "--future-option", "-x"):
            with self.assertRaises(SafetyError, msg=bad):
                check_restore_args([*BASE, bad])

    def test_value_validation(self):
        bad_sets = [
            ["-i", "https://example.org/a.ipsw", "--ecid", "1"],     # URL
            ["-i", "C:/fw/a.zip", "--ecid", "1"],                    # not an ipsw
            ["-i", "C:/fw/a.ipsw", "--ecid", "abc"],                 # invalid ECID
            ["-i", "C:/fw/a.ipsw"],                                  # not bound to a device
            ["--ecid", "1"],                                         # no firmware
            [*BASE, "-i", "C:/fw/b.ipsw"],                           # two firmware files
            [*BASE, "--ecid", "0x99"],                               # two devices
            [*BASE, "--no-erase=yes"],                               # flag with value
            ["-i"],                                                  # missing value
        ]
        for args in bad_sets:
            with self.assertRaises(SafetyError, msg=args):
                check_restore_args(args)


class GateTest(unittest.TestCase):
    def test_codes_are_single_use_and_bound_to_the_action(self):
        gate = ConfirmationGate()
        code = gate.request(ACTION)
        gate.confirm(code, ACTION)
        with self.assertRaises(SafetyError):
            gate.confirm(code, ACTION)
        other = PlannedAction(ActionKind.DEVICE_CHANGE, "Other", "x", reversible=False)
        code = gate.request(ACTION)
        with self.assertRaises(SafetyError):
            gate.confirm(code, other)

    def test_only_one_pending_code_per_kind(self):
        gate = ConfirmationGate()
        first = gate.request(ACTION)
        second = gate.request(ACTION)
        with self.assertRaises(SafetyError):
            gate.confirm(first, ACTION)
        gate.confirm(second, ACTION)

    def test_codes_expire(self):
        gate = ConfirmationGate(ttl=0.05)
        code = gate.request(ACTION)
        time.sleep(0.1)
        self.assertFalse(gate.pending(ActionKind.DEVICE_CHANGE))
        with self.assertRaises(SafetyError):
            gate.confirm(code, ACTION)

    def test_cli_requires_exact_yes(self):
        quiet = lambda *_: None
        self.assertTrue(ask_cli(ACTION, input_fn=lambda _: "yes", print_fn=quiet))
        for answer in ("y", "", "YES please", "no"):
            self.assertFalse(ask_cli(ACTION, input_fn=lambda _, a=answer: a, print_fn=quiet))

    def test_diagnostics_need_no_confirmation(self):
        diag = PlannedAction(ActionKind.DIAGNOSTIC, "Read logs", "", reversible=True)
        self.assertTrue(ask_cli(diag, input_fn=lambda _: "no", print_fn=lambda *_: None))


if __name__ == "__main__":
    unittest.main()
