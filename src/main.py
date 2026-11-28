"""Alternatyvus įėjimo taškas, jei projektas paleidžiamas per PyCharm.

Rekomenduojama paleidimo komanda: ``uv run kursinis --client client_a``
"""

from kursinis import main

if __name__ == "__main__":
    raise SystemExit(main())
