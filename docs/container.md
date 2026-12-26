# DiskHA monitor delivery

The release recipe builds `bm-smart-check` for Linux amd64 from the
DiskHA Git tag. The [operator guide](https://diskha.osoyalce.com/pages/k3s-smart-build/)
covers prerequisites, disk identities and the five daily jobs.

## Publication

Check the BMOps catalog for the confirmed production application and owner.
Request registry publication for the exact release tag through BMOps.
Only the BMOps operator runs `scripts/publish-container.sh` on Sally.
Keep registry, recorder and cluster credentials outside the checkout.

If publication stalls, give the operator the BMOps event ID. Compare the
tagged recipe, Git commit, platform and receipt in
`~/.local/state/bmconhub/publications/bm-smart-check/<tag>/`. Check test and
build results, the offline smoke test and registry verification. Preserve
receipts and reconcile interrupted recording through BMOps. Never overwrite
a published tag. Require both registry copies verified for the same digest.

## Rollout

The operator must prepare the inventory and CronJob templates before an
image-only change. Preserve the current digest during template preparation.
Inspect the diff for unrelated changes. Check the explicit root user for
SMART access and the relay key, read-only mounts and termination log outside
`/dev`. A startup error creating `/dev/termination-log` means the old template
is still in use. Verify all five inventory keys against independent records.

Request each workload by its exact CronJob name through BMOps. Check the
verified digest in every template. A template update alone cannot prove
that a Job ran. Follow the [run checks](https://diskha.osoyalce.com/pages/k3s-smart-check/)
after each scheduled start. Check placement, inventory, exit code and logs.
If necessary, request rollback to a previous verified image through BMOps.
Rollback changes the image only. Preserve the inventory and corrected mounts.
