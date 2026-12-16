"""What a host adds to the catalog's form: host.catalog_extras() returns a list of these."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget


class CatalogExtra(QWidget):
    changed = Signal()

    def suits(self, kind: str) -> bool:
        """Whether items of a kind (software, made-to-order, general) have it."""
        return True

    def load(self, item) -> None:
        """Shows an item's values. item.doc is its file."""

    def save(self, item) -> None:
        """Puts them into item.data. The panel writes the file."""
