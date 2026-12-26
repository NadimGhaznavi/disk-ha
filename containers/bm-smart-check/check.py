import json
import os
import re
import smtplib
import ssl
import subprocess
import sys
from email.message import EmailMessage
from pathlib import Path

RECIPIENT = "nghaznavi@gmail.com"
TLS_DIR = "/run/relay"
EXPECTED_DIR = Path("/run/expected-disks")
BY_ID = Path("/dev/disk/by-id")
# Limit the unexplained raw 197 exception to the pairs observed in issue #1.
KINGSTON_197_MODELS = (
    ("SNS4151S316GD", "S9FM01.6"),
    ("SNS4151S316G", "S9FM01.1"),
)
STATUS_BITS = (
    "command rejected", "device could not be opened", "SMART read incomplete",
    "disk reports failure", "prefailure attribute at threshold",
    "attribute crossed threshold in the past", "device error log has entries",
    "self-test log has failures",
)


def inventory():
    result = subprocess.run(
        ["lsblk", "--json", "--nodeps", "--paths", "--bytes",
         "--output", "NAME,TYPE,TRAN,RM,SIZE"],
        capture_output=True, text=True, check=True, timeout=15,
    )
    report = json.loads(result.stdout)
    if not isinstance(report, dict) or not isinstance(report.get("blockdevices"), list):
        raise ValueError("invalid lsblk inventory")
    devices = []
    for disk in report["blockdevices"]:
        if not isinstance(disk, dict) or not isinstance(disk.get("type"), str):
            raise ValueError("invalid lsblk device")
        transport = disk.get("tran")
        if disk["type"] != "disk" or transport in ("iscsi", "fc", "fcoe"):
            continue
        # Empty USB card-reader slots appear as removable zero-byte disks.
        if transport == "usb" and disk.get("rm") is True and disk.get("size") == 0:
            continue
        device = disk.get("name")
        if not isinstance(device, str) or not re.fullmatch(r"/dev/[^/\s]+", device):
            raise ValueError("invalid lsblk disk path")
        name = os.path.basename(device)
        sys_path = os.path.realpath(f"/sys/class/block/{name}")
        if not sys_path.startswith("/sys/devices/virtual/block/"):
            devices.append(device)
    return devices


def inventory_findings(node, devices):
    """Match the operator's whole-disk IDs against this run's eligible devices."""
    entries = (EXPECTED_DIR / node).read_text(encoding="utf-8").splitlines()
    names = [line.strip() for line in entries if line.strip()]
    if not names:
        raise ValueError("empty expected disk list")
    findings = []
    matched = set()
    for name in names:
        if (name in (".", "..") or "/" in name or not name.isprintable()
                or re.search(r"\s|-part[0-9]+$", name)):
            findings.append("Inventory: expected a whole-disk by-id name")
            continue
        alias = BY_ID / name
        device = os.path.realpath(alias)
        if not alias.is_symlink() or device not in devices:
            findings.append(f"Inventory: expected disk not visible: {name}")
        elif device in matched:
            findings.append(f"Inventory: multiple expected IDs refer to {device}")
        else:
            matched.add(device)
    return findings


def sector_findings(report):
    """Return alert reasons and log-only diagnostics for this disk."""
    attributes = report["ata_smart_attributes"]
    table = attributes.get("table") if isinstance(attributes, dict) else None
    if not isinstance(table, list) or not table:
        return ["ATA attribute table unavailable"], []
    model = report.get("model_name")
    if isinstance(model, str):
        model = model.removeprefix("KINGSTON ")
    firmware = report.get("firmware_version")
    reasons = []
    diagnostics = []
    for attr in table:
        name = attr.get("name") if isinstance(attr, dict) else None
        if not isinstance(name, str) or not name.strip():
            reasons.append("invalid ATA attribute")
            continue
        if name not in ("Current_Pending_Sector", "Offline_Uncorrectable"):
            continue
        raw = attr.get("raw")
        count = raw.get("value") if isinstance(raw, dict) else None
        if type(count) is not int or count < 0:
            reasons.append(f"{name} count unavailable")
        elif (name == "Current_Pending_Sector" and attr.get("id") == 197
              and count == 0x64646464 and (model, firmware) in KINGSTON_197_MODELS):
            diagnostics.append(f"Kingston {model} {firmware} SMART 197 raw={count} "
                               "(vendor encoding unknown)")
        elif count:
            reasons.append(f"{name}={count}")
    return reasons, diagnostics


def inspect(device):
    result = subprocess.run(
        ["/usr/sbin/smartctl", "--all", "--json", device],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode < 0:
        raise ValueError(f"smartctl killed by signal {-result.returncode}")
    report = json.loads(result.stdout)
    if not isinstance(report, dict):
        raise ValueError("invalid smartctl report")
    reasons = [label for bit, label in enumerate(STATUS_BITS)
               if result.returncode & (1 << bit)]
    status = report.get("smart_status")
    passed = status.get("passed") if isinstance(status, dict) else None
    if not isinstance(passed, bool):
        reasons.append("overall SMART health unavailable")
    elif not passed and not result.returncode & 8:
        reasons.append("disk reports failure")
    identity = report.get("serial_number")
    if not isinstance(identity, str) or not identity or not identity.isprintable():
        identity = "serial unavailable"
    if "ata_smart_attributes" in report:
        sectors, diagnostics = sector_findings(report)
        reasons.extend(sectors)
        for diagnostic in diagnostics:
            print(f"{device} ({identity}): {diagnostic}")
    return f"{device} ({identity}): " + (", ".join(reasons) or "OK"), bool(reasons)


def send_alert(node, findings):
    message = EmailMessage()
    message["To"] = message["From"] = RECIPIENT
    message["Subject"] = f"BM DISK ALERT - {node}: {findings[0].split(':')[0]}"
    message.set_content(f"Node: {node}\n" + "\n".join(findings))
    context = ssl.create_default_context(cafile=f"{TLS_DIR}/ca.pem")
    context.load_cert_chain(f"{TLS_DIR}/tls.crt", f"{TLS_DIR}/tls.key")
    # Fail over only while establishing a connection, never after submission.
    try:
        relay = smtplib.SMTP_SSL(os.environ["PRIMARY_RELAY"], 2465,
                                 context=context, timeout=15)
    except (ssl.SSLError, smtplib.SMTPException):
        raise
    except OSError as error:
        print(f"Primary relay unreachable: {error}", file=sys.stderr)
        relay = smtplib.SMTP_SSL(os.environ["BACKUP_RELAY"], 2465,
                                 context=context, timeout=15)
    try:
        relay.send_message(message)
    finally:
        relay.close()


def main():
    node = os.environ["NODE_NAME"]
    findings = []
    try:
        devices = inventory()
        if not devices:
            findings.append("Inventory: no local disks visible")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        devices = []
        findings.append(f"Inventory: {error}")
    if devices:
        try:
            findings.extend(inventory_findings(node, devices))
        except (OSError, ValueError) as error:
            findings.append(f"Inventory: {error}")
    for device in devices:
        try:
            detail, problem = inspect(device)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            detail, problem = f"{device}: SMART unavailable ({error})", True
        print(f"{node}: {detail}")
        if problem:
            findings.append(detail)
    if not findings:
        return 0
    print("\n".join(findings), file=sys.stderr)
    try:
        send_alert(node, findings)
    except (OSError, smtplib.SMTPException) as error:
        print(f"Alert not confirmed: {error}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
