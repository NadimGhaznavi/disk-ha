---
title: "Check a K3s disk monitoring run"
lang: en
locale: en-US
language_name: English
translation_key: disk-ha-k3s-smart-check
permalink: /pages/k3s-smart-check/
---

**Start with the pod logs, even if no email arrived.** Each CronJob checks
one node. A successful run on one host says nothing about its neighbours.

## Find today's pods

Check the cluster context and compare the latest pods with the
[five daily schedules]({{ site.baseurl }}{% link pages/k3s-smart-build.md %}#configure-the-daily-checks).
Use the **NODE** and **AGE** columns to distinguish today's runs from earlier ones.

```sh
kubectl config current-context
kubectl -n bm-smart-check get cronjobs
kubectl -n bm-smart-check get pods -o wide --sort-by=.metadata.creationTimestamp
```

If a pod is missing, check the CronJob and its Jobs. For a pending pod, inspect
its events for placement, image pull or Secret errors. Treat the node as
unchecked until you find a completed run.

Replace `POD_NAME` with the pod from the node you are investigating.

```sh
kubectl -n bm-smart-check describe pod POD_NAME
kubectl -n bm-smart-check logs POD_NAME
```

## Read the result

Find **Exit Code** under the terminated `check` container. Read the log
alongside it. The following codes apply when the checker finishes normally.

- **Exit 0 — No findings.** All expected disks were visible and all inspected
  disks passed. No mail was sent.
- **Exit 1 — Relay accepted the alert.** Confirm receipt, read every finding
  and identify the affected disks.
- **Exit 2 — Delivery unconfirmed.** Read the findings in the log first.
  Check the relay error, DNS, certificate chain and client identity.

Both 1 and 2 produce a failed Job. The manifest sets `backoffLimit: 0`.
A traceback, a killed process or missing device results mean the check may
be incomplete. A traceback can also produce exit 1 without sending mail.

## Check disk coverage

The checker asks `lsblk` for whole disks. It skips virtual block devices,
iSCSI, FC and FCoE transports, and removable USB slots reported as empty
(zero bytes). Inserted media, fixed USB disks and devices of unknown size
remain eligible. A RAID controller may hide physical drives.

The checker compares the [expected disks for this node]({{ site.baseurl }}{% link pages/k3s-smart-build.md %}#register-the-expected-disks)
with the discovered devices using stable `/dev/disk/by-id` links. A change
from `/dev/sda` to `/dev/sdb` is harmless when the same ID still resolves.
A missing ID raises an alert even if another healthy disk takes its place.
The checker also inspects extra disks, but it can only detect the absence
of drives on the list. Keep the list current.

For an **Inventory** alert, compare the node's hardware, by-id links and
ConfigMap entry. Check for an empty scan, missing file, invalid entry or
two aliases pointing to one drive. A configuration error still lets the
checker inspect the disks it can see.

For each discovered disk, the checker runs `smartctl --all --json`.
It reports [SMART status bits](https://manpages.debian.org/bookworm/smartmontools/smartctl.8.en.html#EXIT_STATUS),
failed or unavailable overall health, and nonzero ATA pending or offline
uncorrectable sector counts. Timeouts and incomplete SMART data are findings.
The checker continues to the next disk and groups all problems in one alert.
It starts no self-tests, mounts no filesystems and performs no mirroring or recovery.

On Kingston `SNS4151S316GD` with firmware `S9FM01.6` and `SNS4151S316G` with
`S9FM01.1`, the checker logs `SMART 197 raw=1684300900` without sending
an alert for that reading. Its meaning is unconfirmed. Other positive
pending counts, offline uncorrectable sectors and independent SMART errors
still trigger alerts, even on the same SSD.

## Follow an alert

[![Each scheduled pod checks disks on its own node and sends one message to BMSMTP only when it finds problems.]({{ '/pages/images/k3s-smart.en.svg' | relative_url }})]({{ '/pages/images/k3s-smart.en.svg' | relative_url }})

The subject begins with `BM DISK ALERT` and names the node and first finding.
The body groups all findings for that run. A persistent problem generates a
new alert on each daily check. The checker stores no alert history.

The pod connects to **wintermute** over TLS on port **2465**. If the initial
connection fails with a network error, it tries **neuromancer**. Certificate
errors and SMTP rejections stop delivery. Once submission starts, the checker
never resends through the backup. Relay acceptance alone cannot confirm
inbox delivery.

---

[Documentation index]({{ site.baseurl }}{% link index.md %})
