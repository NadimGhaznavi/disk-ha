---
title: "Build and deploy the K3s disk monitor"
lang: en
locale: en-US
language_name: English
translation_key: disk-ha-k3s-smart-build
permalink: /pages/k3s-smart-build/
toc: true
---

Use this guide to build the **bm-smart-check** image and configure the five
node-specific CronJobs. For an existing installation,
[check the latest run]({{ site.baseurl }}{% link pages/k3s-smart-check.md %}).

The examples use the lab registry, node names and BMSMTP relays. Before
building for another environment, review `RECIPIENT` in
`containers/bm-smart-check/check.py`. It sets both the sender and recipient
at build time. Review the node selectors, schedules, image and relay names in
`k8s/bm-smart-check.yaml` as well.

## Build and verify before publishing

Run the tests from the checkout root with Python 3.11+ and Podman.
The root `Containerfile` copies just the checker into the image.
Use a local tag for verification.

```sh
set -eu
python3 -B -m unittest discover -s tests -p test_bm_smart_check.py -v
image=localhost/bm-smart-check:local-test
podman build --platform linux/amd64 -t "$image" .
podman run --rm --read-only --network none "$image" -c \
  'import runpy; runpy.run_path("/opt/bm-smart-check/check.py")'
podman run --rm --read-only --network none --entrypoint /usr/sbin/smartctl "$image" --version
```

The tests exercise discovery, disk identity matching, SMART parsing, message
construction and relay selection with temporary device links, simulated
command output and simulated TLS and SMTP calls. The two image checks above
verify the binary and Python imports. Before publishing, test the following
cases with simulated drive data and a test SMTP relay.
Keep host devices and production credentials out of these tests.

| Test input | Expected result |
| --- | --- |
| Both expected disks present and healthy | Both logged, exit 0, no message |
| Expected disk missing, remaining disk healthy | One alert names the missing ID, even if a replacement uses the old device path |
| Missing or empty node inventory | Inventory alert, visible disks still checked |
| Incomplete SMART attribute on the first disk | One alert includes the read problem and any findings from later disks |
| Pending sectors or failed SMART status | Exit 1 and one message identifying the node, device, serial if known, and reason |
| Known Kingston raw 197 reading alongside an HDD with two pending and two uncorrectable sectors | Log the SSD reading and send one alert with both HDD counts |
| Disk unreadable but next disk healthy | Alert names the unreadable disk and the log shows the second disk |
| No visible disks, or discovery fails | Inventory alert, never a healthy result |
| Primary cannot be reached | Try the backup using the same verified client identity |
| TLS verification fails, SMTP rejects mail, or connection drops during submission | Exit 2, log unconfirmed delivery, no automatic resend |

## Request publication through BMOps

Use the confirmed application scope in `scope.json`. Check the catalog for
registry publication and workload deployment permissions. If access is
denied, ask the BMOps operator to verify the application, environment and
owner grant. Stop before submitting a request.

```sh
bmops catalog scope.json --lab --json
bmops inventory scope.json --lab --json
```

For an approved, published Git tag, request the build once. For example,
the request for Cedar uses `bmops publish scope.json --tag v2.5.0 --lab --json`.
Record the event ID. Wait for the operator to verify both registry copies.
Match the project, tag, Git commit and image digest in inventory before
requesting rollout.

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

The BMOps operator checks the K3s context and node labels before deployment.

```sh
kubectl config current-context
kubectl get nodes -L kubernetes.io/hostname,kubernetes.io/arch
```

Each node needs its own [BMConHub reader certificate and K3s registry configuration](https://github.com/NadimGhaznavi/bmconhub#pull-from-k3s)
to pull the image. The registry key stays on that node, outside the pod.
Paris, Kermit and Islands use `dnsPolicy: Default` so the pods resolve the
relay names through the nodes' lab DNS servers.

BMSMTP uses implicit TLS on TCP port **2465**.
Use the certificate-matching DNS name for wintermute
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

## Register the expected disks

Before rollout, have the BMOps operator create an `expected-disks` ConfigMap
in the monitor namespace. Keep the inventory outside the public repository.

1. On each node, compare `lsblk -dn -o NAME,TYPE,MODEL,SERIAL,WWN` and
   `ls -l /dev/disk/by-id/` with the physical drive records. Resolve any
   missing drives before recording the list.
2. On the deployment host, prepare one plain text file per Kubernetes node
   in a dedicated directory. Name each file exactly as shown by
   `kubectl get nodes`, for example `neuromancer`. Use one stable whole-disk
   link name per line, such as `wwn-0x5000000000000001`. Omit the directory
   prefix, partition links, comments and duplicate aliases. Include every
   permanent disk whose absence must trigger an alert.
3. Set `inventory` to that directory. Check the generated ConfigMap for all
   five nodes before applying it.

```sh
inventory=/secure/expected-disks
kubectl -n bm-smart-check create configmap expected-disks \
  --from-file="$inventory" --dry-run=client -o yaml
kubectl -n bm-smart-check create configmap expected-disks \
  --from-file="$inventory" --dry-run=client -o yaml | kubectl apply -f -
```

Each pod reads `/run/expected-disks/$NODE_NAME`. The volume is optional
so the checker can start and report missing configuration. A missing,
empty or invalid list prevents a healthy result. After a planned replacement,
verify the new drive and update the inventory using the same procedure.
The checker never learns a new list from a scan.

## Deploy the CronJobs

The BMOps operator prepares the five CronJobs from
`k8s/bm-smart-check.yaml`. For existing jobs preserve the current image
digest while preparing the templates. The checked-in digest predates Cedar.
Verify both relay certificates and the monitor identity before rollout.

The jobs run as root with privileged device access. A read-only `/dev`
mount cannot prevent raw disk commands. Restrict workload changes and
pod creation in the namespace. Keep `terminationMessagePath` at
`/tmp/termination-log` so the runtime can mount it outside the read-only
device tree. Verify the inventory and relay mounts on each template.

```sh
kubectl apply --dry-run=server -f k8s/bm-smart-check.yaml
kubectl -n bm-smart-check get cronjobs
```

After operator preparation and deployment approval, request each CronJob
upgrade separately. For example, the first Cedar request is
`bmops deploy scope.json --workload bm-smart-check-neuromancer --tag v2.5.0 --lab --json`.
Check inventory and confirm the verified digest before continuing with the
remaining jobs. A deployment updates the image only.

[Verify the first run on each node]({{ site.baseurl }}{% link pages/k3s-smart-check.md %}).
Confirm disk visibility and check delivery for any reported findings.

---

[Documentation index]({{ site.baseurl }}{% link index.md %})
