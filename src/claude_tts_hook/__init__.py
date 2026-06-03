from __future__ import annotations

import sys


def main() -> None:
    if sys.stdin.isatty() or len(sys.argv) > 1:
        from .cli import _run_cli
        _run_cli()
    else:
        from .hook import _run_hook
        _run_hook()
