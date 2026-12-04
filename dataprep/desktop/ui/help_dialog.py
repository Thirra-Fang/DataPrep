"""Offline Markdown help dialog with anchor scrolling support."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QDialog, QPushButton, QTextBrowser, QVBoxLayout, QWidget


class HelpDocDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("DataPrep 帮助文档")
        self.resize(960, 740)
        layout = QVBoxLayout(self)
        self.viewer = QTextBrowser(self)
        self.viewer.setOpenLinks(False)
        self.viewer.setOpenExternalLinks(True)
        self.viewer.anchorClicked.connect(self._on_anchor_clicked)
        layout.addWidget(self.viewer)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def load_markdown(self, path: Path) -> None:
        content = path.read_text(encoding="utf-8")
        self.viewer.setMarkdown(content)

    def _on_anchor_clicked(self, url: QUrl) -> None:
        if self._try_scroll_by_fragment(url.fragment()):
            return
        if url.scheme() in ("http", "https"):
            from PySide6.QtGui import QDesktopServices

            QDesktopServices.openUrl(url)

    def _try_scroll_by_fragment(self, fragment: str) -> bool:
        target_fragment = unquote(fragment).strip()
        if not target_fragment:
            return False
        target_text = (
            target_fragment.split("-", 1)[1]
            if "-" in target_fragment
            else target_fragment
        )
        doc = self.viewer.document()
        hits: list[int] = []
        search_cursor = QTextCursor(doc)
        while True:
            found = doc.find(target_text, search_cursor)
            if found.isNull():
                break
            hits.append(found.position())
            search_cursor = found
        if not hits:
            return False
        preferred_pos = hits[-1]
        for pos in hits:
            if pos > 300:
                preferred_pos = pos
                break
        cursor = QTextCursor(doc)
        cursor.setPosition(preferred_pos)
        if cursor.isNull():
            return False
        self.viewer.setTextCursor(cursor)
        rect = self.viewer.cursorRect(cursor)
        scroll_bar = self.viewer.verticalScrollBar()
        target_value = scroll_bar.value() + rect.top()
        scroll_bar.setValue(max(0, min(target_value, scroll_bar.maximum())))
        return True
