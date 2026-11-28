"""Kursinio darbo prototipas: užsakymų pristatymų maršrutų optimizavimas."""

from __future__ import annotations

from .cli.app import main as _main


def main() -> int:
    return _main()


__all__ = ["main"]
