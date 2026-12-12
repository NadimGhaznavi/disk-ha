# Development guidance

Use the shared checkout at `/opt/dev/disk-ha` as the default working directory
for this project. Work there directly unless the user requests a separate worktree.

Read and follow [Coding Guidelines](pages/coding-guidelines.md) before making
development changes in this repository. That document is the canonical guide
for disk-ha's development style, documentation, verification, and release ownership.

Read [Project scope](index.md) for the agreed disk monitoring and mirroring
behavior before changing application workflows. NFS configuration, NFS failover,
disk replacement, and automatic recovery are outside this project's scope.

Apply these guidelines to new and modified files. Keep changes focused on the
requested task; existing content is not a reason to expand the scope into an
unrelated refactor.
