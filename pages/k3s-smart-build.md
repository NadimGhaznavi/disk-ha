---
title: Build the K3s SMART alert container
layout: single
---

Build **bm-smart-check** as a separate image. Each scheduled run checks the
physical disks visible on **one** node and exits. Each of the five CronJobs
can run only on its assigned node.
This image does not install DiskHA, mount filesystems, start disk self-tests,
mirror data, or attempt recovery.

## Disk discovery

The checker inspects whole local disks. It skips empty USB card-reader slots
when `lsblk` reports USB transport, removable media and zero bytes. Inserted
media, fixed USB disks and devices with unknown capacity remain eligible.
If no local disks remain, the checker reports an inventory problem.

Compare the inventory with each host's physical drives. A hardware RAID
controller may hide disks, and a missing disk cannot report SMART status.
The checker decodes the
[smartctl exit status](https://manpages.debian.org/bookworm/smartmontools/smartctl.8.en.html#EXIT_STATUS)
to distinguish read errors from disk faults.

## Build and verify before publishing

On Sally, run these commands from the checkout root. The standalone build
context contains only `Containerfile` and `check.py`. The lab build tag
identifies their contents independently of DiskHA releases.

```sh
set -eu
python3 -B -m unittest discover -s tests -p test_bm_smart_check.py -v
cd containers/bm-smart-check
tag="build-$(sha256sum Containerfile check.py | sha256sum | cut -c1-12)"
image="registry.lab.osoyalce.com/bm-smart-check:$tag"
podman build -f Containerfile -t "$image" .
podman run --rm --network none --entrypoint /usr/sbin/smartctl "$image" --version
podman run --rm --network none --entrypoint /usr/bin/python3 "$image" \
  -c 'import runpy; runpy.run_path("/opt/bm-smart-check/check.py")'
```

Use disposable SMART output and a test SMTP relay before publishing; do not
give a build test host devices or production credentials.

| Test input | Expected result |
| --- | --- |
| Two healthy disks | Both logged, exit 0, no message |
| Pending sectors or failed SMART status | One message identifying the node, device, serial if known, and reason; exit 1 |
| Disk unreadable but next disk healthy | Alert names the unreadable disk; second disk still checked |
| No visible disks, or discovery fails | Inventory alert, never a healthy result |
| Primary cannot be reached | Try the backup using the same verified client identity |
| TLS verification fails, SMTP rejects mail, or connection drops during submission | Exit 2, log unconfirmed delivery, no automatic resend |

After verification, publish with `podman push "$image"` and return to the
checkout root with `cd ../..`.
Record the registry digest for all five jobs. If the registry is unavailable,
stop the deployment.

## Configure the daily checks

The CronJobs use Toronto local time (`America/Toronto`), including daylight
saving changes. They run independently and may overlap.

| Node | Daily start | Schedule |
| --- | --- | --- |
| neuromancer | 4:30 PM | `30 16 * * *` |
| wintermute | 4:35 PM | `35 16 * * *` |
| paris | 4:40 PM | `40 16 * * *` |
| kermit | 4:45 PM | `45 16 * * *` |
| islands | 4:50 PM | `50 16 * * *` |

Check the active K3s context and node labels before deploying:

```sh
kubectl config current-context
kubectl get nodes -L kubernetes.io/hostname,kubernetes.io/arch
```

Each node needs its own [BMConHub reader certificate and K3s registry configuration](https://github.com/NadimGhaznavi/bmconhub#pull-from-k3s)
to pull the image. The registry key stays on that node, outside the pod.
Paris, Kermit and Islands use `dnsPolicy: Default` so the pods resolve the
relay names through the nodes' lab DNS servers.

BMSMTP listens on each relay node's TCP port **2465** using TLS from the
start, not STARTTLS. Use the certificate-matching DNS name for wintermute
as primary and neuromancer as backup. Enroll the monitor's own FreeIPA
client certificate with BMSMTP. Before refreshing either relay, verify that
the exported trust bundle includes the monitor's current leaf certificate.
An issuer-only bundle blocks all application mail.

Only the relays use the Gmail credential. For initial setup, create the
monitor namespace and Secret once using the server CA chain, monitor
certificate chain and private key.

```sh
kubectl create namespace bm-smart-check
kubectl -n bm-smart-check create secret generic relay-client \
  --from-file=ca.pem=/secure/server-ca.pem \
  --from-file=tls.crt=/secure/monitor-chain.pem \
  --from-file=tls.key=/secure/monitor.key
```

The repository's `k8s/bm-smart-check.yaml` pins the verified image by digest.
For upgrades, update the shared image reference to the published digest.
Run from the checkout root after verifying that both relay DNS names match
their certificates and the relay trust bundle includes the monitor certificate.

The pods need privileged access to host devices for SMART commands. A
read-only `/dev` mount cannot prevent raw disk commands. Restrict who can
change the workload or run pods in this namespace. Neither check mounts the
host root filesystem or a Kubernetes API token.

```sh
kubectl apply --dry-run=server -f k8s/bm-smart-check.yaml
kubectl apply -f k8s/bm-smart-check.yaml
kubectl -n bm-smart-check get cronjobs
```

After the first scheduled run, use `kubectl -n bm-smart-check get pods -o wide`
to verify placement, then `kubectl -n bm-smart-check logs POD_NAME` for each
pod. Compare the logged devices with the physical inventory on **that node**.
A missing or Pending job means that node was not checked, not that it is healthy.

Healthy runs exit 0 without email. Each affected node sends one email to
`nghaznavi@gmail.com` per run, with a subject beginning `BM DISK ALERT - `
and the node name. The alert repeats daily while the finding persists.
Exit 1 means BMSMTP accepted the alert. Exit 2 means delivery was unconfirmed.
Both mark the Job as failed without a retry. The checker stores no alert history.
