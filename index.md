---
title: Scheduled Disk Replication with Gmail Alerts
author_profile: true
---

![Architecture](/pages/images/diskha-architecture.png)

## Table of Contents
{:.no_toc}

* TOC
{:toc}

---

## Overview

This project implements basic disk replication between two local disks. **DiskHA** uses `rsync` to synchronize the data and `cron` to schedule it. It ships with easy-to-use *install* and *uninstall* scripts. **DiskHA** also includes a web interface to:

- Choose source and target directories.
- Set a SMART health check (cron) schedule.
- Set a (rsync) data synchronization (cron) schedule.
- Execute a manual (SMART) health check.
- Email a (SMART) disk report to a Gmail account.

**IMPORTANT NOTES**: 

- The `rsync` operation includes the `--delete` flag, which means that delete operations on the source are propagated to the target. This app is about replication, this is **not** a backup solution.
- This app does not support RAID or LVM drives.

### Example Use

I use this software on my NFS server. I have a pair of 8 TB drives. I export the source as read-write. When I have a disk failure, I power down the server and disconnect both drives until I have received a replacement. When the disk arrives, I connect it (power, data), power up, create a filesystem, update the UUID in the `/etc/fstab`. Finally, I fire up **DiskHA**, reconfigure the sync directories and click on *Sync Now*.

This design follows the (K)eep (I)t (S)imple (S)illy principle.

---

## Pre-Requisites

You need to install `msmtp` and setup your Gmail account to use it.

See the [msmtp with Gmail setup]({{ site.baseurl }}{% link pages/msmtp-gmail-setup.md %}).

---

## Download & Install

You can download the latest release tarball from [GitHub](https://github.com/NadimGhaznavi/disk-ha) or you can clone the repo with `git`:

```sh
sudo git clone https://github.com/NadimGhaznavi/disk-ha
cd disk-ha
sudo ./scripts/install.sh
```

- The **DiskHA** software installs into `/opt/prod/diskha`.
- To **permanently uninstall**, run `sudo scripts/uninstall.sh` from the checkout.
  It deletes DiskHA's installation, saved data, database, and accounts, but leaves
  the Gmail credentials in `/root/.msmtprc` and the contents of both drives untouched.

### DiskHA Linux Services

The **DiskHA** software creates four *systemd service units*:

Service | Purpose | Runs as
--- | --- | ---
disk-ha-web | Persistent web interface | diskha
disk-ha-health | Manual disk health check | root
disk-ha-email-report | Requested verbose health email | root
disk-ha-sync | Manual disk synchronization | root

Only the web service runs continuously. The other three are one-shot jobs started from the UI. Scheduled health checks and synchronization run through root’s cron.

There are four service units, but only one persistent application server.

---

## Configuring the Web Interface

Network and timeout settings are in `/opt/prod/diskha/conf/diskha.json`.
See [listener configuration]({{ site.baseurl }}{% link pages/web-interface.md %}#listener-configuration)
for defaults, overrides, and restart instructions.

---

## The Web Interface

The [web interface](/pages/images/web-interface.png) is broken down into sections.

### Drive Configuration

![Drive Configuration](/pages/images/drive-config.png)

The source and destination directories are configured here. These should be on two different local disks.

### Health Check Schdule

![Heatth Check Schedule](/pages/images/health-check-schedule.png)

The `cron` health check schedule is set here. Run `man 5 crontab` to learn about cron job scheduling.

### Data Sync Schedule

![Data Sync Schedule](/pages/images/data-sync-schedule.png)

Configure the `cron` data sync schedule here.

### Disk Health

![Disk Health](/pages/images/disk-health.png)

This section shows the latest disk health check results and includes a *Run Now* button to manually trigger a health check.

### Email Notification

![Email Notification](/pages/images/email-notification.png)

This section shows the configured Gmail address and also includes an *Email Health Check* button. This can be used to test your email notification configuration.


---

## Development

Follow the [coding guidelines]({{ site.baseurl }}{% link pages/coding-guidelines.md %})
when contributing changes.

## Separate K3s disk monitor

[Build the SMART alert container]({{ site.baseurl }}{% link pages/k3s-smart-build.md %})
for neuromancer, wintermute, paris, kermit and islands. It monitors local
disks independently of DiskHA without installing DiskHA or mirroring data.

## Comments? Questions? Feedback?

If you like this project and/or find it useful. Please give the [GitHub Repo](https://github.com/NadimGhaznavi/disk-ha/stargazers) a star.

Please contact me if you find any bugs or would like to see additional features.
