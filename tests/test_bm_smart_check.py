"""Exercise the standalone K3s monitor without disks or mail credentials."""
import importlib.util
import json
import os
from pathlib import Path
import smtplib
import subprocess
import unittest
from unittest.mock import call, patch


SOURCE = Path(__file__).resolve().parents[1] / "containers/bm-smart-check/check.py"
spec = importlib.util.spec_from_file_location("bm_smart_check", SOURCE)
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


def disk(name, transport="usb", removable=True, size=0):
    return dict(name="/dev/" + name, type="disk", tran=transport, rm=removable, size=size)


class SmartCheckTests(unittest.TestCase):
    def setUp(self):
        self.devices = []
        self.run = self.enterContext(patch.object(subprocess, "run"))
        self.run.side_effect = self.lsblk
        self.send = self.enterContext(patch.object(monitor, "send_alert"))
        self.inspect = self.enterContext(patch.object(monitor, "inspect"))
        self.enterContext(patch.dict(os.environ, NODE_NAME="fixture"))

    def lsblk(self, args, **kwargs):
        self.assertEqual(args[0], "lsblk")
        self.assertIn("--bytes", args)
        self.assertEqual(set(args[args.index("--output") + 1].split(",")),
                         {"NAME", "TYPE", "TRAN", "RM", "SIZE"})
        return subprocess.CompletedProcess(args, 0, json.dumps({"blockdevices": self.devices}))

    def test_empty_slots_do_not_reach_smartctl_or_trigger_mail(self):
        self.devices = [disk("fixed", "sata", False, 1024)] + [
            disk(f"slot{i}") for i in range(5)
        ]
        self.inspect.return_value = ("OK", False)
        self.assertEqual(monitor.main(), 0)
        self.inspect.assert_called_once_with("/dev/fixed")
        self.send.assert_not_called()

    def test_only_known_empty_removable_usb_devices_are_excluded(self):
        self.devices = [
            disk("empty"), disk("loaded", size=4096), disk("usb-hdd", removable=False),
            disk("unknown-size", size=None), disk("unknown-rm", removable=None),
            disk("other", transport="sata"), disk("unknown-transport", transport=None),
        ]
        self.assertEqual(monitor.inventory(), [d["name"] for d in self.devices[1:]])

    def test_only_empty_slots_still_reports_missing_inventory(self):
        self.devices = [disk("empty")]
        self.assertEqual(monitor.main(), 1)
        self.inspect.assert_not_called()
        self.send.assert_called_once_with("fixture", ["Inventory: no local disks visible"])

    def test_inserted_media_is_checked_and_persistent_alerts_repeat(self):
        self.devices = [disk("reader")]
        self.assertEqual(monitor.inventory(), [])
        self.devices[0]["size"] = 8192
        self.inspect.return_value = ("reader: pending sectors", True)
        for _ in range(2):
            self.assertEqual(monitor.main(), 1)
        self.assertEqual(self.inspect.call_args_list, [call("/dev/reader")] * 2)
        self.assertEqual(self.send.call_args_list,
                         [call("fixture", ["reader: pending sectors"])] * 2)

    def test_unreadable_disk_does_not_stop_checks_or_hide_delivery_failure(self):
        self.devices = [disk("empty"), disk("bad", size=512), disk("good", size=512)]
        self.inspect.side_effect = [subprocess.TimeoutExpired("smartctl", 60), ("OK", False)]
        self.send.side_effect = smtplib.SMTPException("rejected")
        self.assertEqual(monitor.main(), 2)
        self.assertEqual(self.inspect.call_args_list, [call("/dev/bad"), call("/dev/good")])
        self.send.assert_called_once()
        self.assertIn("/dev/bad: SMART unavailable", self.send.call_args.args[1][0])
