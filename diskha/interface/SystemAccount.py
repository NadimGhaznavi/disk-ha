"""Provision a persistent, non-login Linux service account."""

import grp
import os
from pathlib import Path
import pwd
import subprocess

from diskha.constants.DDiskHA import DDiskHA


class SystemAccount:
    @staticmethod
    def provision():
        if os.geteuid() != 0:
            raise PermissionError("Run account provisioning as root.")
        try:
            group = grp.getgrnam(DDiskHA.SERVICE_GROUP)
        except KeyError:
            subprocess.run([DDiskHA.GROUPADD, "--system", DDiskHA.SERVICE_GROUP],
                           check=True, timeout=30)
            group = grp.getgrnam(DDiskHA.SERVICE_GROUP)
        if group.gr_gid == 0:
            raise ValueError("The service group must not be root.")
        try:
            account = pwd.getpwnam(DDiskHA.SERVICE_USER)
        except KeyError:
            subprocess.run(
                [DDiskHA.USERADD, "--system", "--gid", DDiskHA.SERVICE_GROUP,
                 "--home-dir", DDiskHA.INSTALL_DIR, "--no-create-home",
                 "--shell", DDiskHA.NOLOGIN, DDiskHA.SERVICE_USER], check=True, timeout=30)
            account = pwd.getpwnam(DDiskHA.SERVICE_USER)
        home_matches = account.pw_dir == DDiskHA.INSTALL_DIR
        if account.pw_dir == DDiskHA.LEGACY_INSTALL_DIR:
            root = Path(DDiskHA.INSTALL_DIR)
            home_matches = root.exists() and root.samefile(account.pw_dir)
        SystemAccount._validate(account, group, home_matches)
        return account

    @staticmethod
    def _validate(account, group, home_matches):
        mismatches = []
        if account.pw_uid == 0:
            mismatches.append("UID is 0; a non-root account is required")
        if account.pw_gid != group.gr_gid:
            mismatches.append(f"primary GID is {account.pw_gid}; expected {group.gr_gid} "
                              f"({DDiskHA.SERVICE_GROUP})")
        if account.pw_shell != DDiskHA.NOLOGIN:
            mismatches.append(f"shell is {account.pw_shell!r}; expected {DDiskHA.NOLOGIN!r}")
        if not home_matches:
            mismatches.append(f"home is {account.pw_dir!r}; expected {DDiskHA.INSTALL_DIR!r} "
                              "or the legacy home with a matching installation alias")
        if mismatches:
            raise ValueError(f"Existing {DDiskHA.SERVICE_USER} account is incompatible: "
                             + "; ".join(mismatches) + ".")

    @staticmethod
    def remove():
        if os.geteuid() != 0:
            raise PermissionError("Run account removal as root.")
        try:
            group = grp.getgrnam(DDiskHA.SERVICE_GROUP)
        except KeyError:
            group = None
        try:
            account = pwd.getpwnam(DDiskHA.SERVICE_USER)
        except KeyError:
            account = None
        if group is not None and (group.gr_gid == 0 or set(group.gr_mem) - {DDiskHA.SERVICE_USER}):
            raise ValueError("Cannot remove a root or shared service group.")
        if account is not None:
            if group is None:
                raise ValueError("Cannot verify the service account without its group.")
            SystemAccount._validate(account, group, account.pw_dir in
                                    (DDiskHA.INSTALL_DIR, DDiskHA.LEGACY_INSTALL_DIR))
            # Do not let userdel recursively remove a home or follow an installation alias.
            subprocess.run([DDiskHA.USERDEL, DDiskHA.SERVICE_USER], check=True, timeout=30)
        # Some systems remove the private group as part of userdel.
        try:
            grp.getgrnam(DDiskHA.SERVICE_GROUP)
        except KeyError:
            return
        subprocess.run([DDiskHA.GROUPDEL, DDiskHA.SERVICE_GROUP], check=True, timeout=30)
