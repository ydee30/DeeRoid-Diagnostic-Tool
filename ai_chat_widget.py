import re
from datetime import datetime

from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QPalette
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
    QPushButton, QLabel, QScrollArea, QFrame, QApplication
)


def _is_dark_from_palette(widget: QWidget) -> bool:
    pal = widget.palette()
    base = pal.color(QPalette.ColorRole.Window)
    luminance = 0.2126 * base.redF() + 0.7152 * base.greenF() + 0.0722 * base.blueF()
    return luminance < 0.5


class TypingIndicator(QWidget):
    def __init__(self):
        super().__init__()
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._i = 0
        self.setFixedHeight(28)

        row = QHBoxLayout(self)
        row.setContentsMargins(12, 2, 12, 2)
        self.label = QLabel("Alex is typing")
        self.label.setFont(QFont("Segoe UI", 11))
        self.label.setStyleSheet("color:#94a3b8;")
        row.addWidget(self.label)
        row.addStretch()

    def start(self):
        self._timer.start(400)
        self.setVisible(True)

    def stop(self):
        self._timer.stop()
        self.setVisible(False)

    def _tick(self):
        dots = "." * (self._i % 4)
        self.label.setText(f"Alex is typing{dots}")
        self._i += 1


class MessageBubble(QFrame):
    def __init__(self, message: str, is_user: bool, is_dark_mode: bool):
        super().__init__()
        self.is_user = is_user
        self.is_dark = is_dark_mode
        self.raw = message
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        # Minimal timestamp above bubble (faint)
        ts = QLabel(datetime.now().strftime("%H:%M"))
        ts.setFont(QFont("Segoe UI", 9))
        ts.setStyleSheet("color:#94a3b8;")
        ts.setAlignment(Qt.AlignmentFlag.AlignRight if self.is_user else Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(ts)

        content = QTextEdit()
        content.setReadOnly(True)
        content.setFrameStyle(QFrame.Shape.NoFrame)
        content.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        text_color = "#e5e7eb" if self.is_dark else "#1f2937"
        html = f"<div style='color:{text_color};font-size:14px;line-height:1.5'>{self._format_html(self.raw)}</div>"
        content.setHtml(html)
        content.setStyleSheet("QTextEdit{background:transparent; padding:0;}")

        # Auto height
        content.document().setTextWidth(520)  # consistent bubble width
        h = int(content.document().size().height()) + 6
        content.setFixedHeight(max(28, min(h, 600)))

        layout.addWidget(content)
        self._style()

    def _style(self):
        if self.is_user:
            self.setStyleSheet("""
                QFrame {
                    background-color: rgba(16,185,129,0.10);
                    border: 1px solid rgba(16,185,129,0.25);
                    border-radius: 14px;
                    margin: 6px 8px 6px 60px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame {
                    background-color: rgba(59,130,246,0.06);
                    border: 1px solid rgba(59,130,246,0.18);
                    border-radius: 14px;
                    margin: 6px 60px 6px 8px;
                }
            """)

    def _format_html(self, text: str) -> str:
        # \`\`\`code\`\`\` blocks
        def repl_block(m):
            code = (m.group(1) or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            bg = "#111827" if self.is_dark else "#f3f4f6"
            fg = "#e5e7eb" if self.is_dark else "#111827"
            border = "rgba(148,163,184,0.28)"
            return f"<pre style='background:{bg};color:{fg};border:1px solid {border};border-radius:8px;padding:10px;white-space:pre-wrap;overflow-x:auto;'><code>{code}</code></pre>"
        html = re.sub(r"\`\`\`(?:[a-zA-Z0-9_+-]*)\n([\s\S]*?)\`\`\`", repl_block, text)

        # inline `code`
        def repl_inline(m):
            c = m.group(1).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
            bg = "rgba(148,163,184,0.22)" if self.is_dark else "rgba(30,58,138,0.14)"
            return f"<code style='background:{bg};padding:1px 5px;border-radius:6px;font-family:Consolas,Menlo,monospace;'>{c}</code>"
        html = re.sub(r"`([^`]+)`", repl_inline, html)

        # bullets and paragraphs
        blocks = []
        for para in html.split("\n\n"):
            p = para.strip()
            if not p:
                continue
            if p.startswith("<pre"):
                blocks.append(p)
            else:
                lines = [ln.strip() for ln in p.split("\n")]
                items = [ln[2:].strip() for ln in lines if ln.startswith("• ") or ln.startswith("- ")]
                if items:
                    blocks.append("<ul style='margin:8px 0 8px 18px'>" + "".join([f"<li style='margin:6px 0'>{i}</li>" for i in items]) + "</ul>")
                else:
                    blocks.append(f"<p style='margin:6px 0'>{p}</p>")
        return "\n".join(blocks) if blocks else f"<p>{html}</p>"


class ChatWorker(QThread):
    response_ready = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, chat_handler, message, context=None):
        super().__init__()
        self.chat_handler = chat_handler
        self.message = message
        self.context = context or {}

    def run(self):
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            resp = loop.run_until_complete(self.chat_handler.get_enhanced_response(self.message, self.context))
            loop.close()
            self.response_ready.emit(resp)
        except Exception as e:
            self.error_occurred.emit(str(e))


class EnhancedChatWidget(QWidget):
    """Simple minimal header, clean bubbles, compact input."""
    def __init__(self, chat_handler, parent=None, is_dark_mode: bool | None = None):
        super().__init__(parent)
        self.chat_handler = chat_handler
        self.is_dark = is_dark_mode if is_dark_mode is not None else _is_dark_from_palette(self)
        self.typing = TypingIndicator()
        self.worker = None
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header (minimal)
        header = QFrame()
        border = "rgba(59,130,246,0.25)" if self.is_dark else "rgba(59,130,246,0.18)"
        bg = "#0f172a" if self.is_dark else "#ffffff"
        header.setStyleSheet(f"QFrame{{background:{bg}; border-bottom:1px solid {border};}}")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 10, 16, 10)
        avatar = QLabel("🤖")
        avatar.setFont(QFont("Segoe UI", 22))
        title = QLabel("Alex — AI Technician")
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.DemiBold))
        title.setStyleSheet("color:#1e40af;")
        status = QLabel("• Online")
        status.setFont(QFont("Segoe UI", 11))
        status.setStyleSheet("color:#10b981;")
        hl.addWidget(avatar)
        hl.addWidget(title)
        hl.addSpacing(6)
        hl.addWidget(status)
        hl.addStretch()
        root.addWidget(header)

        # Messages area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.messages = QWidget()
        self.col = QVBoxLayout(self.messages)
        self.col.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.col.setContentsMargins(12, 12, 12, 12)
        self.col.setSpacing(6)
        self.scroll.setWidget(self.messages)

        # Background behind messages
        bg_frame = QFrame()
        bg_frame.setStyleSheet(f"QFrame{{background:{('#0f172a' if self.is_dark else '#f8fafc')}}}")
        wrap = QVBoxLayout(bg_frame)
        wrap.setContentsMargins(0, 0, 0, 0)
        wrap.addWidget(self.scroll)
        root.addWidget(bg_frame, 1)

        # Input
        input_frame = QFrame()
        top_border = "rgba(59,130,246,0.25)" if self.is_dark else "rgba(59,130,246,0.18)"
        input_bg = "#0f172a" if self.is_dark else "#ffffff"
        input_frame.setStyleSheet(f"QFrame{{background:{input_bg}; border-top:1px solid {top_border};}}")
        il = QVBoxLayout(input_frame)
        il.setContentsMargins(12, 10, 12, 10)
        il.setSpacing(8)

        self.input = QTextEdit()
        text_color = "#e2e8f0" if self.is_dark else "#1e293b"
        fill = "#1e293b" if self.is_dark else "#f8fafc"
        il.addWidget(self.input)
        self.input.setPlaceholderText("Message Alex… (Enter to send, Shift+Enter for newline)")
        self.input.setStyleSheet(f"""
            QTextEdit {{
                border: 2px solid rgba(59,130,246,0.32);
                border-radius: 12px;
                padding: 10px 12px;
                font-size: 14px;
                background:{fill};
                color:{text_color};
            }}
            QTextEdit:focus {{ border-color: rgba(59,130,246,0.55); }}
        """)
        pal = self.input.palette()
        pal.setColor(QPalette.ColorRole.PlaceholderText, QColor("#9aa3af" if self.is_dark else "#6b7280"))
        self.input.setPalette(pal)
        self.input.setMinimumHeight(44)
        self.input.setMaximumHeight(120)
        self.input.textChanged.connect(self._autosize)

        row = QHBoxLayout()
        row.addStretch()
        self.send_btn = QPushButton("Send")
        self.send_btn.setFixedSize(88, 38)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 rgba(59,130,246,1.0), stop:1 rgba(37,99,235,0.90));
                border: none; border-radius: 10px; color: white; font-weight: 600;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 rgba(37,99,235,1.0), stop:1 rgba(29,78,216,0.90));
            }
            QPushButton:disabled { background:#e5e7eb; color:#9ca3af; }
        """)
        self.send_btn.clicked.connect(self.send_message)
        row.addWidget(self.send_btn)
        il.addLayout(row)
        root.addWidget(input_frame)

        # Key handling
        self.input.installEventFilter(self)

        # Welcome message
        self._add_welcome()

    def _add_welcome(self):
        welcome = "Hi! I’m Alex. Tell me what’s happening with your PC and I’ll help troubleshoot."
        self.col.addWidget(MessageBubble(welcome, is_user=False, is_dark_mode=self.is_dark))
        self._scroll_bottom()

    def eventFilter(self, obj, event):
        if obj is self.input and event.type() == event.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    return False
                else:
                    self.send_message()
                    return True
        return super().eventFilter(obj, event)

    def _autosize(self):
        doc = self.input.document()
        doc.setTextWidth(self.input.viewport().width())
        h = int(doc.size().height()) + 10
        self.input.setMinimumHeight(min(max(44, h), 120))

    def send_message(self):
        text = self.input.toPlainText().strip()
        if not text:
            return
        self.col.addWidget(MessageBubble(text, is_user=True, is_dark_mode=self.is_dark))
        self.input.clear()
        self.send_btn.setEnabled(False)

        # typing indicator
        self.col.addWidget(self.typing)
        self.typing.start()
        self._scroll_bottom()

        # ask AI
        ctx = {'current_module': getattr(self.parent(), 'current_module', 'chat'), 'timestamp': datetime.now().isoformat()}
        self.worker = ChatWorker(self.chat_handler, text, ctx)
        self.worker.response_ready.connect(self._on_ai)
        self.worker.error_occurred.connect(self._on_err)
        self.worker.start()

    def _on_ai(self, resp: dict):
        self.typing.stop()
        self.col.removeWidget(self.typing)
        self.typing.setParent(None)

        content = resp.get('content', 'No response')
        self.col.addWidget(MessageBubble(content, is_user=False, is_dark_mode=self.is_dark))
        self.send_btn.setEnabled(True)
        self.input.setFocus()
        self._scroll_bottom()

    def _on_err(self, msg: str):
        self.typing.stop()
        self.col.removeWidget(self.typing)
        self.typing.setParent(None)

        err = f"I’m having trouble right now: {msg}\n\nTry again in a moment."
        self.col.addWidget(MessageBubble(err, is_user=False, is_dark_mode=self.is_dark))
        self.send_btn.setEnabled(True)
        self.input.setFocus()
        self._scroll_bottom()

    def _scroll_bottom(self):
        QTimer.singleShot(40, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()
        ))

    # Keep API stable if other code references it
    def clear_chat(self):
        if hasattr(self.chat_handler, "clear_conversation"):
            self.chat_handler.clear_conversation()
        for i in reversed(range(self.col.count())):
            w = self.col.itemAt(i).widget()
            if w:
                w.setParent(None)
        self._add_welcome()

    def handle_quick_action(self, *_args, **_kwargs):
        # No quick actions in simplified UI; method kept for compatibility.
        pass
