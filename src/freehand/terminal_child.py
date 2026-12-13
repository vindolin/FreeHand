"""Acquire the PTY in a fresh interpreter, not a preexec_fn inside the threaded web server."""
from __future__ import annotations

import os
import sys


def main() -> None:
    import fcntl
    import termios
    from freehand.runtime import shellenv
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)
    shell = sys.argv[-1]
    # The bundled Python needs LD_LIBRARY_PATH to start; the interactive shell must not inherit AppImage libraries.
    env = shellenv.clean_appimage_env(dict(os.environ))
    os.execve(shell, [shell, "-i"], env)


if __name__ == "__main__":
    main()
