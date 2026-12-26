"""Exercise the standalone K3s monitor without disks or mail credentials."""
import importlib.util
import io
import json
import os
from pathlib import Path
import smtplib
import ssl
import subprocess
import tempfile
import unittest
from unittest.mock import call, patch


SOURCE = Path(__file__).resolve().parents[1] / "containers/bm-smart-check/check.py"
spec = importlib.util.spec_from_file_location("bm_smart_check", SOURCE)
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


def disk(name, transport="usb", removable=True, size=0):
    return dict(name="/dev/" + name, type="disk", tran=transport, rm=removable, size=size)


def kingston(model="KINGSTON SNS4151S316GD", firmware="S9FM01.6"):
    return {
        "serial_number": "A", "smart_status": {"passed": True},
        "model_name": model, "firmware_version": firmware,
        "ata_smart_attributes": {"table": [
            {"id": 197, "name": "Current_Pending_Sector", "raw": {"value": 1684300900}},
        ]},
    }


class SmartCheckTests(unittest.TestCase):
    def setUp(self):
        self.devices = []
        self.run = self.enterContext(patch.object(subprocess, "run"))
        self.run.side_effect = self.lsblk
        self.send = self.enterContext(patch.object(monitor, "send_alert"))
        self.inspect = self.enterContext(patch.object(monitor, "inspect"))
        self.enterContext(patch.object(monitor, "inventory_findings", return_value=[]))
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


class MonitorRunTests(unittest.TestCase):
    """Run discovery, SMART parsing and message delivery against fake external I/O."""

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.expected = root / "fixture"
        self.expected.write_text("wwn-A\nwwn-B\n")
        self.by_id = root / "by-id"
        self.by_id.mkdir()
        (self.by_id / "wwn-A").symlink_to("/dev/first")
        (self.by_id / "wwn-B").symlink_to("/dev/second")
        self.enterContext(patch.object(monitor, "EXPECTED_DIR", root))
        self.enterContext(patch.object(monitor, "BY_ID", self.by_id))
        self.enterContext(patch.dict(os.environ, NODE_NAME="fixture",
                                     PRIMARY_RELAY="primary", BACKUP_RELAY="backup"))
        self.out = self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        self.err = self.enterContext(patch("sys.stderr", new_callable=io.StringIO))
        self.run = self.enterContext(patch.object(subprocess, "run"))
        self.tls = self.enterContext(patch.object(ssl, "create_default_context"))
        self.connect = self.enterContext(patch.object(smtplib, "SMTP_SSL"))
        self.relay = self.connect.return_value
        self.first = {"serial_number": "A", "smart_status": {"passed": True}}
        self.second = {"serial_number": "B", "smart_status": {"passed": True}}

    def check(self, *reports):
        self.run.reset_mock()
        self.connect.reset_mock()
        self.out.seek(0)
        self.out.truncate()
        devices = [disk(name, "sata", False, 4096) for name, _, _ in reports]
        self.run.side_effect = [
            subprocess.CompletedProcess([], 0, json.dumps({"blockdevices": devices})),
            *(subprocess.CompletedProcess([], code, data if isinstance(data, str) else json.dumps(data))
              for _, code, data in reports),
        ]
        result = monitor.main()
        commands = self.run.call_args_list[1:]
        self.assertEqual([c.args[0] for c in commands], [
            ["/usr/sbin/smartctl", "--all", "--json", d["name"]] for d in devices
        ])
        self.assertTrue(all(c.kwargs["timeout"] == 60 for c in commands))
        return result

    def alert(self):
        self.relay.send_message.assert_called_once()
        self.relay.close.assert_called_once_with()
        return self.relay.send_message.call_args.args[0]

    def test_healthy_renumbered_disks_and_extra_media_are_all_checked(self):
        (self.by_id / "wwn-B").unlink()
        (self.by_id / "wwn-B").symlink_to("/dev/renamed")
        self.assertEqual(self.check(("renamed", 0, self.second), ("first", 0, self.first),
                                    ("extra", 0, {"smart_status": {"passed": True}})), 0)
        self.assertIn("/dev/renamed (B): OK", self.out.getvalue())
        self.connect.assert_not_called()

    def test_one_missing_disk_raises_alert_even_with_healthy_survivor(self):
        self.assertEqual(self.check(("first", 0, self.first)), 1)
        message = self.alert()
        self.assertIn("wwn-B", message.get_content())
        self.assertNotIn("wwn-A", message.get_content())
        self.assertIn("/dev/first (A): OK", self.out.getvalue())

    def test_new_disk_at_old_path_cannot_satisfy_missing_identity(self):
        (self.by_id / "wwn-B").unlink()
        self.assertEqual(self.check(("first", 0, self.first),
                                    ("second", 0, dict(self.second, serial_number="C"))), 1)
        self.assertIn("wwn-B", self.alert().get_content())

    def test_missing_node_file_does_not_use_another_nodes_inventory(self):
        self.expected.rename(self.expected.with_name("other"))
        self.assertEqual(self.check(("first", 0, self.first), ("second", 0, self.second)), 1)
        self.assertIn("Inventory", self.alert().get_content())

    def test_two_aliases_for_one_drive_cannot_count_as_two_disks(self):
        (self.by_id / "ata-A").symlink_to("/dev/first")
        self.expected.write_text("wwn-A\nata-A\n")
        self.assertEqual(self.check(("first", 0, self.first)), 1)
        self.assertIn("multiple expected IDs refer to /dev/first", self.alert().get_content())

    def test_invalid_expected_list_is_an_alert_and_preserves_disk_findings(self):
        for contents in ("\n", "../first", "wwn-A\nwwn-A", "wwn-A-part1"):
            with self.subTest(contents=contents):
                self.expected.write_text(contents)
                self.assertEqual(self.check(("first", 8, self.first)), 1)
                body = self.alert().get_content()
                self.assertIn("Inventory", body)
                self.assertIn("disk reports failure", body)

    def test_partial_smart_data_does_not_hide_a_second_failure(self):
        self.first["ata_smart_attributes"] = {
            "table": [{"name": "Current_Pending_Sector", "raw": {}}]}
        self.second["smart_status"]["passed"] = False
        self.assertEqual(self.check(("first", 0, self.first), ("second", 0, self.second)), 1)
        message = self.alert()
        self.assertEqual(message["From"], monitor.RECIPIENT)
        self.assertEqual(message["To"], monitor.RECIPIENT)
        self.assertIn("BM DISK ALERT - fixture: /dev/first", message["Subject"])
        body = message.get_content()
        self.assertIn("Node: fixture", body)
        self.assertIn("Current_Pending_Sector", body)
        self.assertIn("/dev/second (B): disk reports failure", body)

    def test_invalid_smart_shapes_never_report_healthy_or_abort(self):
        for report in ('{"smart_status":', None, [], {}, {"smart_status": None},
                       {"smart_status": {"passed": "false"}},
                       dict(self.first, ata_smart_attributes=None),
                       dict(self.first, ata_smart_attributes={"table": []}),
                       dict(self.first, ata_smart_attributes={"table": [None]}),
                       dict(self.first, ata_smart_attributes={"table": [{}]}),
                       dict(self.first, ata_smart_attributes={"table": [
                           {"name": "Offline_Uncorrectable", "raw": {"value": False}}]})):
            with self.subTest(report=report):
                self.assertEqual(self.check(("first", 0, report), ("second", 0, self.second)), 1)
                self.assertIn("/dev/first", self.alert().get_content())
                self.assertIn("/dev/second (B): OK", self.out.getvalue())

    def test_sector_counts_and_smart_exit_bits_reach_one_alert(self):
        self.first["ata_smart_attributes"] = {"table": [
            {"name": "Current_Pending_Sector", "raw": {"value": 3}},
            {"name": "Offline_Uncorrectable", "raw": {"value": 2}},
        ]}
        self.assertEqual(self.check(("first", 0, self.first), ("second", 68, self.second)), 1)
        body = self.alert().get_content()
        for detail in ("Current_Pending_Sector=3", "Offline_Uncorrectable=2",
                       "SMART read incomplete", "device error log has entries"):
            self.assertIn(detail, body)

    def test_known_kingston_reading_is_logged_without_mail(self):
        for model, firmware in (("SNS4151S316GD", "S9FM01.6"), ("SNS4151S316G", "S9FM01.1")):
            for prefix in ("KINGSTON ", ""):
                with self.subTest(model=prefix + model, firmware=firmware):
                    report = kingston(prefix + model, firmware)
                    self.assertEqual(self.check(("first", 0, report), ("second", 0, self.second)), 0)
                    self.connect.assert_not_called()
                    self.assertIn("/dev/first (A): OK", self.out.getvalue())
                    self.assertIn("197 raw=1684300900", self.out.getvalue())
                    self.assertNotIn("Current_Pending_Sector=", self.out.getvalue())

    def test_kingston_exception_requires_matching_model_and_firmware(self):
        for model, firmware in (
            ("KINGSTON SNS4151S316GD", "S9FM01.1"),
            ("KINGSTON SNS4151S316G", "S9FM01.6"),
            ("KINGSTON SNS4151S316GD2", "S9FM01.6"),
            ("OTHER SNS4151S316GD", "S9FM01.6"),
            (None, "S9FM01.6"), ("KINGSTON SNS4151S316GD", None),
        ):
            with self.subTest(model=model, firmware=firmware):
                report = kingston(model, firmware)
                self.assertEqual(self.check(("first", 0, report), ("second", 0, self.second)), 1)
                self.assertIn("Current_Pending_Sector=1684300900", self.alert().get_content())

    def test_kingston_other_readings_still_alert(self):
        for attr_id, name, count, expected in (
            (197, "Current_Pending_Sector", 2, "Current_Pending_Sector=2"),
            (197, "Current_Pending_Sector", 1684300901, "Current_Pending_Sector=1684300901"),
            (197, "Current_Pending_Sector", None, "Current_Pending_Sector count unavailable"),
            (None, "Current_Pending_Sector", 1684300900, "Current_Pending_Sector=1684300900"),
            (197, "Offline_Uncorrectable", 1684300900, "Offline_Uncorrectable=1684300900"),
            (198, "Offline_Uncorrectable", 1684300900, "Offline_Uncorrectable=1684300900"),
        ):
            with self.subTest(attr_id=attr_id, name=name, count=count):
                report = kingston()
                report["ata_smart_attributes"]["table"][0].update(
                    id=attr_id, name=name, raw={"value": count})
                self.assertEqual(self.check(("first", 0, report), ("second", 0, self.second)), 1)
                self.assertIn(expected, self.alert().get_content())

    def test_kingston_reading_preserves_independent_errors_on_same_drive(self):
        failed = kingston()
        failed["smart_status"]["passed"] = False
        bad_sector = kingston()
        bad_sector["ata_smart_attributes"]["table"].append(
            {"id": 198, "name": "Offline_Uncorrectable", "raw": {"value": 2}})
        for code, report, expected in (
            (0, failed, "disk reports failure"),
            (0, dict(kingston(), smart_status={}), "overall SMART health unavailable"),
            (4, kingston(), "SMART read incomplete"),
            (8, kingston(), "disk reports failure"),
            (64, kingston(), "device error log has entries"),
            (0, bad_sector, "Offline_Uncorrectable=2"),
        ):
            with self.subTest(code=code, expected=expected):
                self.assertEqual(self.check(("first", code, report), ("second", 0, self.second)), 1)
                body = self.alert().get_content()
                self.assertIn(f"/dev/first (A): {expected}", body)
                self.assertNotIn("1684300900", body)
                self.assertIn("197 raw=1684300900", self.out.getvalue())

    def test_western_digital_sector_alerts_survive_kingston_in_either_order(self):
        hdd = dict(self.second, model_name="WDC", ata_smart_attributes={"table": [
            {"id": 197, "name": "Current_Pending_Sector", "raw": {"value": 2}},
            {"id": 198, "name": "Offline_Uncorrectable", "raw": {"value": 2}},
        ]})
        drives = (("first", 0, kingston()), ("second", 0, hdd))
        for order in (drives, drives[::-1]):
            with self.subTest(first=order[0][0]):
                self.assertEqual(self.check(*order), 1)
                message = self.alert()
                self.assertIn("/dev/second", message["Subject"])
                body = message.get_content()
                self.assertNotIn("/dev/first", body)
                self.assertIn("/dev/second (B)", body)
                self.assertIn("Current_Pending_Sector=2", body)
                self.assertIn("Offline_Uncorrectable=2", body)

    def test_network_failure_uses_backup_with_same_tls_identity(self):
        self.connect.side_effect = [ConnectionRefusedError(), self.relay]
        self.assertEqual(self.check(("first", 8, self.first), ("second", 0, self.second)), 1)
        self.tls.assert_called_once_with(cafile="/run/relay/ca.pem")
        self.tls.return_value.load_cert_chain.assert_called_once_with(
            "/run/relay/tls.crt", "/run/relay/tls.key")
        self.assertEqual(self.connect.call_args_list, [
            call(host, 2465, context=self.tls.return_value, timeout=15)
            for host in ("primary", "backup")])
        self.alert()

    def test_tls_and_smtp_rejections_never_fail_over(self):
        for error in (ssl.SSLCertVerificationError(), smtplib.SMTPConnectError(421, b"busy")):
            with self.subTest(error=error):
                self.connect.side_effect = error
                self.assertEqual(self.check(("first", 8, self.first), ("second", 0, self.second)), 2)
                self.connect.assert_called_once()
                self.relay.send_message.assert_not_called()
                self.assertIn("Alert not confirmed", self.err.getvalue())

    def test_failed_submission_closes_connection_without_resending(self):
        for error in (smtplib.SMTPServerDisconnected(), smtplib.SMTPDataError(550, b"rejected")):
            with self.subTest(error=error):
                self.relay.send_message.side_effect = error
                self.assertEqual(self.check(("first", 8, self.first), ("second", 0, self.second)), 2)
                self.connect.assert_called_once()
                self.assertEqual(self.connect.call_args.args[0], "primary")
                self.alert()
