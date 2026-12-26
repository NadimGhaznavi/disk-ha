---
title: "Legacy bare-metal DiskHA"
lang: en
locale: en-US
language_name: English
translation_key: disk-ha-legacy
permalink: /pages/legacy/
---

This guide is for existing **bare-metal** installations. For the current
container, use the [K3s monitor guide]({{ site.baseurl }}{% link pages/k3s-smart-check.md %}).

The legacy server monitors two local disks and mirrors a source directory
to a recovery disk on a schedule. **The mirror propagates deletions.** Keep
a separate backup. Disk replacement and recovery are manual. NFS configuration
and failover are outside DiskHA's scope.

[![Legacy DiskHA architecture with local disk monitoring and mirroring.]({{ '/pages/images/diskha-architecture.png' | relative_url }})]({{ '/pages/images/diskha-architecture.png' | relative_url }})

## Installation and services

Review the [host requirements]({{ site.baseurl }}{% link pages/web-interface.md %}#install-and-manage)
and [configure msmtp for Gmail]({{ site.baseurl }}{% link pages/msmtp-gmail-setup.md %})
before installing from the checkout.

```sh
git clone https://github.com/NadimGhaznavi/disk-ha
cd disk-ha
sudo ./scripts/install.sh
```

The installer uses `/opt/prod/diskha`. Only the web server runs continuously.
Root's cron schedules health checks and synchronization. The web interface
starts the other services on demand.

| Service | Purpose | Account |
| --- | --- | --- |
| `disk-ha-web` | Web interface | diskha |
| `disk-ha-health` | Manual health check | root |
| `disk-ha-email-report` | Verbose health email | root |
| `disk-ha-sync` | Manual synchronization | root |

## Configure the two drives

Open the [web interface]({{ site.baseurl }}{% link pages/web-interface.md %})
on port `23300` by default. See the [full screen]({{ '/pages/images/web-interface.png' | relative_url }})
or [listener configuration]({{ site.baseurl }}{% link pages/web-interface.md %}#listener-configuration).

1. [Choose the source and target]({{ '/pages/images/drive-config.png' | relative_url }}) on two different local disks. Check the direction and filesystem UUIDs before saving. RAID and LVM are unsupported.
2. Set the [health check schedule]({{ '/pages/images/health-check-schedule.png' | relative_url }}) and [sync schedule]({{ '/pages/images/data-sync-schedule.png' | relative_url }}). Review the [mirror safeguards]({{ site.baseurl }}{% link pages/data-sync.md %}) before selecting **Sync Now**.
3. Use **Run Now** in [Disk Health]({{ '/pages/images/disk-health.png' | relative_url }}) to check both disks. Review the [health results]({{ site.baseurl }}{% link pages/disk-health.md %}) and use [Email Health Check]({{ '/pages/images/email-notification.png' | relative_url }}) to request a full report.

## Permanent removal

Running `sudo scripts/uninstall.sh` from the checkout removes the installation,
saved data, database and accounts. It leaves `/root/.msmtprc` and both monitored
drives untouched.

---

[Documentation index]({{ site.baseurl }}{% link index.md %})
