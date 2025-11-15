# go_like_chinese_chars.py
import sys
import random
from PyQt5.QtCore import Qt, pyqtSignal, QRectF, QPointF
from PyQt5.QtGui import QPainter, QPen, QBrush, QColor, QFont, QFontMetrics, QPixmap

from PyQt5.QtWidgets import (
    QApplication, QWidget, QMainWindow, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QSizePolicy, QMessageBox, QFrame, QTextEdit
)

import minilzo
sys.modules["lzo"] = minilzo  # 伪装成 lzo，readmdict 会用它
from readmdict import MDX
from bs4 import BeautifulSoup

import pygame

pygame.mixer.init()
sound_place = pygame.mixer.Sound("Assets/sounds/place.mp3")

# 一些配色 & 常量
BOARD_SIZE = 19
MARGIN = 30
LINE_COLOR = QColor("#2e2e2e")
BG_TOP = QColor("#f8f4ea")
BG_BOTTOM = QColor("#ecd9a3")
STAR_COLOR = QColor("#444")
STAR_RADIUS = 4
STONE_SHADOW = QColor(0, 0, 0, 55)
STONE_BLACK = QColor("#202020")
STONE_RED = QColor("#c92a2a")

TEXT_BLACK = QColor("#e9ecef")
TEXT_RED = QColor("#fff5f5")

GRID_THICK = 1.5
STAR_POINTS = [
    (3, 3), (3, 9), (3, 15),
    (9, 3), (9, 9), (9, 15),
    (15, 3), (15, 9), (15, 15),
]


def read_chars_from_file(filename):
    with open(filename, "r", encoding="utf-8") as f:
        # 去掉换行符
        chars = [line.strip() for line in f if line.strip()]
    return chars

# 随机取一个汉字
def random_char(chars):
    return random.choice(chars)

chrs = read_chars_from_file("Assets/symbol.txt")

def random_cjk():
    return random_char(chrs)
    #return chr(random.randint(0x4E00, 0x9FFF))

class ChineseDict:
    """封装 MDX 词典加载与查询"""
    def __init__(self, mdx_path: str):
        self.mdx = MDX(mdx_path, encoding="utf-8")
        self.headwords = [*self.mdx]
        self.items = [*self.mdx.items()]

    def parse_result(self, result: str) -> str:
        """解析 MDX 条目为可显示文本"""
        soup = BeautifulSoup(result, "html.parser")

        headword = soup.hw.get_text() if soup.hw else ""
        pinyin = soup.py.get_text() if soup.py else ""
        info = [e.get_text() for e in soup.find_all("e")]

        definitions = []
        for p in soup.find_all("p"):
            label = p.get("n") or p.get("t") or ""
            definitions.append(f"{label} {p.get_text()}")

        output = f"词头: {headword}\n拼音: {pinyin}\n信息: {info}\n释义:\n"
        for d in definitions:
            output += f" - {d}\n"
        return output

    def lookup(self, word: str) -> str:
        """查询汉字，返回解析后的字符串"""
        if not word:
            return ""
        target = word.encode("utf-8")
        if target in self.headwords:
            idx = self.headwords.index(target)
            result = self.items[idx][1].decode("utf-8")
            return self.parse_result(result)
        else:
            return f"未找到: {word}"


class PreviewPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(320)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.turn_color = STONE_BLACK
        self.hover_char = None
        self.setAutoFillBackground(True)

        # 标题
        self.title = QLabel("棋子释义", self)
        self.title.setStyleSheet("font-size:20px; font-weight:600;")

        # 当前手方
        self.turn_label = QLabel("当前手方：黑", self)
        self.turn_label.setStyleSheet("margin-top:6px; font-weight:600;")

        # 操作提示
        self.hint = QLabel("左键：落子\n右键：悔棋（退一步）", self)
        self.hint.setStyleSheet("color:#666; margin-top:6px;")

        # 字典释义显示区（多行可滚动）
        self.explain = QTextEdit(self)
        self.explain.setReadOnly(True)
        self.explain.setStyleSheet("margin-top:10px; font-size:14px; color:#333;")
        self.explain.setText("将鼠标移到空交点上看看~")

        # 字典初始化
        self.dict_obj = ChineseDict("Assets/AncientChineseDictV2/AncientChineseDict.mdx")

        # 布局
        lay = QVBoxLayout(self)
        lay.addWidget(self.title)
        hl = QFrame(self)
        hl.setFrameShape(QFrame.HLine)
        lay.addWidget(hl)
        lay.addWidget(self.turn_label)
        lay.addWidget(self.hint)
        lay.addSpacing(8)
        lay.addWidget(self.explain, 1)
        lay.addStretch(1)

    def update_turn(self, is_black_turn: bool):
        self.turn_color = STONE_BLACK if is_black_turn else STONE_RED
        self.turn_label.setText("当前手方：黑" if is_black_turn else "当前手方：红")

    def update_hover(self, ch: str, color: QColor):
        self.hover_char = ch
        if not ch:
            self.explain.setText("将鼠标移到空交点上看看~")
        else:
            explanation = self.dict_obj.lookup(ch)
            self.explain.setText(explanation)


class BoardWidget(QWidget):
    """棋盘与交互"""
    hoverChanged = pyqtSignal(str, QColor)
    turnChanged = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(960, 960)

        self.cell = 0
        self.is_black_turn = True
        self.stones = {}
        self.history = []
        self.hover_pos = None

        # 下一手要用的汉字
        self.next_char = random_cjk()

    # ---------- 逻辑 ----------
    def reset(self):
        self.is_black_turn = True
        self.stones.clear()
        self.history.clear()
        self.hover_pos = None
        self.next_char = random_cjk()   # 重置时也重新生成
        self.turnChanged.emit(self.is_black_turn)
        self.update()


    def undo(self):
        if not self.history:
            return
        last = self.history.pop()
        if last in self.stones:
            del self.stones[last]
        self.is_black_turn = not self.is_black_turn
        self.turnChanged.emit(self.is_black_turn)

        # 悔棋后也重新生成一个新汉字，保证一致
        self.next_char = random_cjk()

        self.update()


    # ---------- 事件 ----------
    def mouseMoveEvent(self, event):
        pos = event.pos()
        rc = self.pos_to_rc(pos)
        if rc is None :
            self.hover_pos = None
            self.hoverChanged.emit("", QColor())
            self.update()
            return
        if rc in self.stones:
            self.hoverChanged.emit(self.stones[rc][1], QColor())
            self.update()
            return
        self.hover_pos = rc
        color = STONE_BLACK if self.is_black_turn else STONE_RED
        # 悬浮时用 next_char
        self.hoverChanged.emit(self.next_char, color)
        self.update()

    def leaveEvent(self, e):
        self.hover_pos = None
        self.hoverChanged.emit("", QColor())
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.undo()
            return
        if event.button() != Qt.LeftButton or self.hover_pos is None:
            return
        if self.hover_pos in self.stones:
            return

        # 使用 next_char 落子
        self.stones[self.hover_pos] = (self.is_black_turn, self.next_char)
        self.history.append(self.hover_pos)
        sound_place.play()

        # 切换手方
        self.is_black_turn = not self.is_black_turn
        self.turnChanged.emit(self.is_black_turn)

        # 为下一手生成新汉字
        self.next_char = random_cjk()

        self.update()

    # ---------- 几何 ----------
    def rc_to_pos(self, r, c):
        # 返回该交点的窗口坐标
        x0 = MARGIN
        y0 = MARGIN
        return QPointF(x0 + c * self.cell, y0 + r * self.cell)

    def pos_to_rc(self, pos):
        # 将鼠标像素点映射到最近交点（容差半格）
        if self.cell <= 0:
            return None
        x, y = pos.x(), pos.y()
        x0 = MARGIN
        y0 = MARGIN
        size = (BOARD_SIZE - 1) * self.cell
        if not (x0 - self.cell * 0.5 <= x <= x0 + size + self.cell * 0.5 and
                y0 - self.cell * 0.5 <= y <= y0 + size + self.cell * 0.5):
            return None
        c = round((x - x0) / self.cell)
        r = round((y - y0) / self.cell)
        if 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
            # 容差：必须距离该交点不超过 0.45*cell
            px = x0 + c * self.cell
            py = y0 + r * self.cell
            if abs(px - x) <= self.cell * 0.45 and abs(py - y) <= self.cell * 0.45:
                return (r, c)
        return None

    # ---------- 绘制 ----------
    def paintEvent(self, e):
        super().paintEvent(e)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()

        # 网格参数
        size = min(w, h) - MARGIN * 2
        self.cell = size / (BOARD_SIZE - 1)

        # 网格边界
        left = MARGIN
        top = MARGIN
        right = left + (BOARD_SIZE - 1) * self.cell
        bottom = top + (BOARD_SIZE - 1) * self.cell

        # 背景贴图（限制在外边框矩形内部）
        board_rect = QRectF(left - 14, top - 14,
                            (BOARD_SIZE - 1) * self.cell + 28,
                            (BOARD_SIZE - 1) * self.cell + 28)
        pixmap = QPixmap("Assets/images/shinkaya3.jpg")  # 换成你的图片路径
        painter.drawPixmap(board_rect, pixmap, QRectF(pixmap.rect()))

        # 外边框线
        frame_pen = QPen(QColor("#7b5b1c"))
        frame_pen.setWidthF(8)
        painter.setPen(frame_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(QRectF(left - 14, top - 14,
                                       (BOARD_SIZE - 1) * self.cell + 28,
                                       (BOARD_SIZE - 1) * self.cell + 28))

        # 画网格
        pen = QPen(LINE_COLOR)
        pen.setWidthF(GRID_THICK)
        painter.setPen(pen)

        for i in range(BOARD_SIZE):
            y = top + i * self.cell
            painter.drawLine(int(left), int(y), int(right), int(y))
        for j in range(BOARD_SIZE):
            x = left + j * self.cell
            painter.drawLine(int(x), int(top), int(x), int(bottom))

        # 星位
        painter.setBrush(QBrush(STAR_COLOR))
        painter.setPen(Qt.NoPen)
        for (r, c) in STAR_POINTS:
            p = self.rc_to_pos(r, c)
            painter.drawEllipse(QPointF(p.x(), p.y()), STAR_RADIUS, STAR_RADIUS)

        for (r, c), (is_black, ch) in self.stones.items():
            self.draw_stone(painter, r, c, is_black, ch)

        # 悬浮预览：始终使用 next_char
        if self.hover_pos is not None and self.hover_pos not in self.stones:
            r, c = self.hover_pos
            is_black = self.is_black_turn
            self.draw_stone(painter, r, c, is_black, self.next_char, preview=True)

    def draw_stone(self, painter: QPainter, r, c, is_black, ch, preview=False):
        p = self.rc_to_pos(r, c)
        radius = self.cell * 0.42
        # 阴影
        painter.setBrush(QBrush(STONE_SHADOW))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(p.x() + 2.2, p.y() + 3.2), radius, radius)

        # 棋子主体
        color = STONE_BLACK if is_black else STONE_RED
        brush = QBrush(color)
        if preview:
            # 预览做成半透明
            brush.setColor(QColor(color.red(), color.green(), color.blue(), 140))
        painter.setBrush(brush)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(p.x(), p.y()), radius, radius)

        # 汉字
        if ch:
            painter.setPen(TEXT_BLACK if is_black else TEXT_RED)
            font = QFont("Microsoft YaHei UI", max(10, int(radius)))
            font.setBold(True)
            painter.setFont(font)
            fm = QFontMetrics(font)
            tw = fm.horizontalAdvance(ch)
            th = fm.ascent()
            painter.drawText(QPointF(p.x() - tw / 2, p.y() + th / 2 - 2), ch)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("汉字棋 · 19×19")
        self.resize(1000, 760)

        self.board = BoardWidget()
        self.panel = PreviewPanel()

        # 顶部工具栏（简单按钮）
        self.btn_reset = QPushButton("新局")
        self.btn_undo = QPushButton("悔棋")
        self.btn_about = QPushButton("关于")
        self.btn_reset.clicked.connect(self.board.reset)
        self.btn_undo.clicked.connect(self.board.undo)
        self.btn_about.clicked.connect(self.show_about)

        bar = QVBoxLayout()
        for b in (self.btn_reset, self.btn_undo, self.btn_about):
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("""
                QPushButton{
                    padding:8px 14px; border-radius:10px; 
                    background:#1f2937; color:#f8fafc; font-weight:600;
                }
                QPushButton:hover{ background:#111827; }
                QPushButton:pressed{ background:#0b1220; }
            """)
            bar.addWidget(b)
        bar.addStretch(1)

        left = QHBoxLayout()
        left.addLayout(bar)
        left.addStretch(1) 
        left.addWidget(self.board, 1)
        left.addStretch(1) 

        root = QHBoxLayout()
        left_wrap = QWidget()
        left_wrap.setLayout(left)
        root.addWidget(left_wrap, 1)
        root.addWidget(self.panel)

        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

        # 信号连接
        self.board.hoverChanged.connect(self.on_hover_changed)
        self.board.turnChanged.connect(self.panel.update_turn)
        # 初始手方
        self.panel.update_turn(True)

        # 整体样式
        self.setStyleSheet("""
            QMainWindow {   
                background-image: url(Assets/images/tatami.png);
            }
            QLabel { font-family:"Microsoft YaHei UI"; }
        """)

    def on_hover_changed(self, ch: str, color: QColor):
        if not ch or not color:
            self.panel.update_hover(None, None)
        else:
            self.panel.update_hover(ch, color)

    def show_about(self):
        QMessageBox.information(
            self, "关于",
            "汉字棋（演示版）\n\n"
            "· 19×19 棋盘，黑红轮流落子\n"
            "· 每颗棋子随机一个汉字\n"
            "· 鼠标悬浮空点时，右侧显示落子示意\n"
            "· 右键悔棋\n\n"
            "本示例仅演示界面与交互，不包含围棋吃子判定。"
        )

def main():
    app = QApplication(sys.argv)
    mw = MainWindow()
    mw.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
