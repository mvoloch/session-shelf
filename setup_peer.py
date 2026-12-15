"""Pair a peer using a literal alias from the current user's SSH config."""
from pathlib import Path
import re
import shlex
import stat

import discovery
import jobs


_SAFE_ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_MAX_CONFIG_BYTES = 1024 * 1024


def _literal_alias(value):
    """Accept a simple SSH alias, excluding patterns and option-like values."""
    return (isinstance(value, str) and value not in (".", "..")
            and _SAFE_ALIAS.fullmatch(value) is not None)


def aliases() -> list[str]:
    """Return literal Host aliases from ~/.ssh/config, ignoring includes."""
    config = Path.home() / ".ssh" / "config"
    try:
        discovery.safe(config)
        mode = config.lstat()
        if not stat.S_ISREG(mode.st_mode) or mode.st_size > _MAX_CONFIG_BYTES:
            return []
        with config.open("rb") as stream:
            raw = stream.read(_MAX_CONFIG_BYTES + 1)
        if len(raw) > _MAX_CONFIG_BYTES:
            return []
        lines = raw.decode("utf-8").splitlines()
    except (OSError, UnicodeError, ValueError):
        return []

    found = []
    seen = set()
    for line in lines:
        try:
            parts = shlex.split(line, comments=True, posix=True)
        except ValueError:
            continue
        if len(parts) < 2 or parts[0].casefold() != "host":
            continue
        for candidate in parts[1:]:
            # SSH Host supports wildcard and negated patterns. Neither is a
            # concrete destination that this pairing flow can safely select.
            if candidate.startswith("!") or not _literal_alias(candidate):
                continue
            if candidate not in seen:
                found.append(candidate)
                seen.add(candidate)
    return found


def pair(alias: str) -> str:
    """Revalidate an offered alias and register it as a peer."""
    if not _literal_alias(alias) or alias not in aliases():
        raise ValueError("Alias is not a literal host in the user's SSH config")
    return jobs.Jobs().register(alias)
