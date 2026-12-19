import json
import os
import smtplib
import ssl
import subprocess
import sys
from email.message import EmailMessage

RECIPIENT = "nghaznavi@gmail.com"
TLS_DIR = "/run/relay"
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
    devices = []
    for disk in json.loads(result.stdout)["blockdevices"]:
        if disk["type"] != "disk" or disk["tran"] in ("iscsi", "fc", "fcoe"):
            continue
        # Empty USB card-reader slots appear as removable zero-byte disks.
        if disk["tran"] == "usb" and disk["rm"] is True and disk["size"] == 0:
            continue
        name = os.path.basename(disk["name"])
        sys_path = os.path.realpath(f"/sys/class/block/{name}")
        if not sys_path.startswith("/sys/devices/virtual/block/"):
            devices.append(disk["name"])
    return devices


def inspect(device):
    result = subprocess.run(
        ["/usr/sbin/smartctl", "--all", "--json", device],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode < 0:
        raise ValueError(f"smartctl killed by signal {-result.returncode}")
    report = json.loads(result.stdout)
    reasons = [label for bit, label in enumerate(STATUS_BITS)
               if result.returncode & (1 << bit)]
    passed = report.get("smart_status", {}).get("passed")
    if passed is None:
        reasons.append("overall SMART health unavailable")
    elif not passed and not result.returncode & 8:
        reasons.append("disk reports failure")
    for attr in report.get("ata_smart_attributes", {}).get("table", []):
        if attr["name"] in ("Current_Pending_Sector", "Offline_Uncorrectable"):
            count = attr["raw"]["value"]
            if count:
                reasons.append(f"{attr['name']}={count}")
    identity = report.get("serial_number", "serial unavailable")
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
