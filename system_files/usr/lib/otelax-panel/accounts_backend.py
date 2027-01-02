"""Otelax Settings - Pure Accounts & groups helper (no GTK, strict validation)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
GROUP_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


@dataclass(frozen=True)
class LocalAccount:
    username: str
    uid: int
    gid: int
    home: str
    shell: str
    is_admin: bool = False


def validate_username(username: str) -> str:
    clean = (username or "").strip()
    if not USERNAME_RE.match(clean):
        raise ValueError(f"Nombre de usuario inválido: '{username}'")
    return clean


def validate_group(group: str) -> str:
    clean = (group or "").strip()
    if not GROUP_RE.match(clean):
        raise ValueError(f"Nombre de grupo inválido: '{group}'")
    return clean


def parse_passwd_and_groups(passwd_text: str, group_text: str) -> Tuple[LocalAccount, ...]:
    """Extract human local accounts (uid >= 1000, excluding nobody) and admin membership."""
    admin_users: set[str] = set()
    for line in (group_text or "").splitlines():
        parts = line.split(":")
        if len(parts) >= 4 and parts[0] in ("wheel", "sudo"):
            for member in parts[3].split(","):
                if member.strip():
                    admin_users.add(member.strip())

    accounts: List[LocalAccount] = []
    for line in (passwd_text or "").splitlines():
        parts = line.split(":")
        if len(parts) < 7:
            continue
        name = parts[0].strip()
        try:
            uid = int(parts[2])
            gid = int(parts[3])
        except ValueError:
            continue
        if uid < 1000 or uid == 65534:
            continue
        accounts.append(
            LocalAccount(
                username=name,
                uid=uid,
                gid=gid,
                home=parts[5].strip(),
                shell=parts[6].strip(),
                is_admin=name in admin_users,
            )
        )
    accounts.sort(key=lambda a: a.uid)
    return tuple(accounts)


def list_local_accounts(
    passwd_path: Path = Path("/etc/passwd"),
    group_path: Path = Path("/etc/group"),
) -> Tuple[LocalAccount, ...]:
    try:
        passwd_text = passwd_path.read_text(encoding="utf-8")
        group_text = group_path.read_text(encoding="utf-8")
    except OSError:
        return ()
    return parse_passwd_and_groups(passwd_text, group_text)


def build_add_user_command(username: str, is_admin: bool = False) -> List[str]:
    valid = validate_username(username)
    cmd = ["pkexec", "useradd", "-m"]
    if is_admin:
        cmd.extend(["-G", "wheel"])
    cmd.append(valid)
    return cmd


def build_set_group_command(username: str, group: str) -> List[str]:
    return ["pkexec", "usermod", "-aG", validate_group(group), validate_username(username)]


def build_change_password_terminal_command(username: str) -> List[str]:
    valid = validate_username(username)
    return ["foot", "-e", "pkexec", "passwd", valid]
