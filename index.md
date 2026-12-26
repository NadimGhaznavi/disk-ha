---
title: DiskHA
layout: single
lang: en
locale: en-US
language_name: English
translation_key: disk-ha-home
permalink: /
---

Every afternoon, **bm-smart-check** checks for missing drives and reads
SMART data from local disks on five K3s nodes. Each node runs its own
container, logs the results and sends one email through BMSMTP if it finds
a problem.

[Check a run]({{ site.baseurl }}{% link pages/k3s-smart-check.md %}){: .btn}
[Build and deploy]({{ site.baseurl }}{% link pages/k3s-smart-build.md %}){: .btn}

## Did every disk get checked?

The [node and relay diagram]({{ site.baseurl }}{% link pages/k3s-smart-check.md %}#follow-an-alert)
shows the five daily checks scheduled from **4:30 to 4:50 PM Toronto time**.
Healthy runs are silent. A node that missed its check can also be silent.

- **No email.** Find today's pod for each node. Compare the logged drives
  with the physical inventory.
- **Alert email.** Match the node and drive serial to the hardware.
  Read all findings in the message.
- **Failed Job.** Check the exit code and logs. A run that successfully
  reported a disk problem also counts as failed.

The container monitors disks only. Operators handle disk replacement and recovery.

## Legacy bare-metal installations

The [bare-metal guide]({{ site.baseurl }}{% link pages/legacy.md %}) covers
the [web interface]({{ site.baseurl }}{% link pages/web-interface.md %}),
[two-disk mirroring]({{ site.baseurl }}{% link pages/data-sync.md %}),
[scheduled health checks]({{ site.baseurl }}{% link pages/disk-health.md %})
and [Gmail setup]({{ site.baseurl }}{% link pages/msmtp-gmail-setup.md %}) for existing installations.

## Development

[Source on GitHub](https://github.com/NadimGhaznavi/disk-ha) ·
[Coding guidelines]({{ site.baseurl }}{% link pages/coding-guidelines.md %}) ·
[Report an issue](https://github.com/NadimGhaznavi/disk-ha/issues)
