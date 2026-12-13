"""The environment bash commands get (`shell_environment_policy`). Standard library only.

Freehand does not sandbox commands, so this is not a security boundary; it keeps API keys and tokens out of commands
for people who ask for that, so the model does not see them in a command's output by accident.
"""
from __future__ import annotations

import fnmatch
import os
from typing import Any

CORE_ENV = {"HOME", "LANG", "LC_ALL", "LC_CTYPE", "LOGNAME", "PATH", "SHELL", "TERM", "TMPDIR", "USER", "TZ",
            "FREEHAND_HOME", "FREEHAND_SESSION"}
DEFAULT_ENV_EXCLUDES = ("*KEY*", "*SECRET*", "*TOKEN*")


def _inside(path: str, root: str) -> bool:
    try:
        return os.path.commonpath((os.path.realpath(path), root)) == root
    except ValueError:
        return False


def clean_appimage_env(env: dict[str, str]) -> dict[str, str]:
    """Drop library paths that belong to a mounted AppImage.

    An AppImage puts its bundled libraries first on LD_LIBRARY_PATH. A system binary started from that environment
    then loads the bundle's older libraries; the 0.1.5 AppImage ships readline 8.2, for example, and system bash
    5.3 aborts with "undefined symbol: rl_print_keybinding" before it can run a command. Only entries inside
    APPDIR are removed, so a person's own library paths survive.
    """
    out = dict(env)
    appdir = out.get("APPDIR")
    if not appdir:
        return out
    root = os.path.realpath(appdir)
    for key in ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT"):
        value = out.get(key)
        if not value:
            continue
        if key == "LD_PRELOAD":
            parts = value.replace(os.pathsep, " ").split()
            separator = " "
        else:
            parts = value.split(os.pathsep)
            separator = os.pathsep
        kept = [part for part in parts if part and not _inside(part, root)]
        if kept:
            out[key] = separator.join(kept)
        else:
            out.pop(key, None)
    return out


def filter_env(env: dict[str, str], env_policy: dict[str, Any] | None = None) -> dict[str, str]:
    """Subprocess environment filtering according to `shell_environment_policy`.

    Defaults to inherit="all" with ignore_default_excludes=True so user workflows keep working out of the box;
    setting ignore_default_excludes=False drops variables matching *KEY*, *SECRET*, *TOKEN* (case-insensitive).
    """
    out = clean_appimage_env(env)
    if not isinstance(env_policy, dict) or not env_policy:
        return out
    inherit = str(env_policy.get("inherit") or "all").lower()
    if inherit == "none":
        out = {}
    elif inherit == "core":
        out = {k: v for k, v in out.items() if k in CORE_ENV}
    ignore_defaults = env_policy.get("ignore_default_excludes", True)
    excludes = list(DEFAULT_ENV_EXCLUDES) if ignore_defaults is False else []
    excludes += [str(p) for p in (env_policy.get("exclude") or []) if isinstance(p, str)]
    if excludes:
        pats = [p.upper() for p in excludes]
        out = {k: v for k, v in out.items() if not any(fnmatch.fnmatchcase(k.upper(), p) for p in pats)}
    only = [str(p).upper() for p in (env_policy.get("include_only") or []) if isinstance(p, str)]
    if only:
        out = {k: v for k, v in out.items() if any(fnmatch.fnmatchcase(k.upper(), p) for p in only)}
    for k, v in (env_policy.get("set") or {}).items():
        if isinstance(k, str) and v is not None:
            out[k] = str(v)
    return out
