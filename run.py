# go_like_chinese_chars.py
import sys
import random
from PyQt5.QtCore import Qt, pyqtSignal, QRectF, QPointF
from PyQt5.QtGui import QPainter, QPen, QBrush, QColor, QFont, QFontMetrics, QPixmap, QIcon, QWheelEvent
from PyQt5.QtWidgets import (
    QApplication, QWidget, QMainWindow, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QSizePolicy, QMessageBox, QFrame, QTextEdit
)
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton
from PyQt5.QtGui import QIcon
from PyQt5.QtCore import QSize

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

class SideBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        # 默认窄条宽度和展开宽度
        self.collapsed_width = 60
        self.expanded_width = 200
        self.setFixedWidth(self.collapsed_width)

        # 固定暗色背景，不透明
        self.setStyleSheet("""
            QWidget#SideBar {
                background-color: #1e1e1e;  /* 暗色背景 */
            }
            QPushButton {
                background: #1e1e1e;       /* 按钮背景同侧边栏 */
                border: none;
                color: #f1f5f9;
                text-align: left;
                padding-left: 10px;
            }
            QPushButton:hover {
                background: #333333;        /* Hover深灰色 */
                border-radius: 5px;
            }
            QPushButton:pressed {
                background: #444444;        /* 按下更深色 */
            }
        """)
        self.setObjectName("SideBar")

        # 垂直布局
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 20, 0, 20)
        self.layout.setSpacing(10)

        # 创建按钮（图标+文字）
        self.buttons = []
        self.add_button("新局", "Assets/icons/reset.png")
        self.add_button("悔棋", "Assets/icons/undo.png")
        self.add_button("关于", "Assets/icons/about.png")

        self.layout.addStretch()

        # 宽度动画
        self.animation = QPropertyAnimation(self, b"minimumWidth")
        self.animation.setDuration(200)

        # 鼠标事件追踪
        self.setMouseTracking(True)

    def add_button(self, text, icon_path):
        btn = QPushButton(text)
        btn.setIcon(QIcon(icon_path))
        btn.setIconSize(QSize(32, 32))
        btn.setCursor(Qt.PointingHandCursor)
        btn.installEventFilter(self)
        self.layout.addWidget(btn)
        self.buttons.append(btn)
        return btn

    def enterEvent(self, event):
        # 鼠标进入展开
        self.animate_width(self.expanded_width)
        super().enterEvent(event)

    def leaveEvent(self, event):
        # 鼠标离开收起
        self.animate_width(self.collapsed_width)
        super().leaveEvent(event)

    def animate_width(self, target_width):
        self.animation.stop()
        self.animation.setStartValue(self.width())
        self.animation.setEndValue(target_width)
        self.animation.start()

    def eventFilter(self, obj, event):
        # 按钮 hover 效果已由样式控制
        return super().eventFilter(obj, event)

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

        # 字典释义显示区（多行可滚动）
        self.explain = QTextEdit(self)
        self.explain.setReadOnly(True)
        self.explain.setStyleSheet("margin-top:10px; font-size:14px; color:#333;")
        self.explain.setText("将鼠标移到棋子上看看~")

        # 字典初始化
        self.dict_obj = ChineseDict("Assets/AncientChineseDictV2/AncientChineseDict.mdx")

        # 布局
        lay = QVBoxLayout(self)
        lay.addWidget(self.title)
        hl = QFrame(self)
        hl.setFrameShape(QFrame.HLine)
        lay.addWidget(hl)
        lay.addSpacing(8)
        lay.addWidget(self.explain, 1)
        lay.addStretch(1)

    def update_turn(self, is_black_turn: bool):
        self.turn_color = STONE_BLACK if is_black_turn else STONE_RED

    def update_hover(self, ch: str, color: QColor):
        self.hover_char = ch
        if not ch:
            self.explain.setText("将鼠标移到棋子上看看~")
        else:
            explanation = self.dict_obj.lookup(ch)
            self.explain.setText(explanation)

class GameWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pad = PadWidget()
        self.board = BoardWidget()

        game_layout = QHBoxLayout(self)
        game_layout.addWidget(self.board, 1)
        game_layout.addWidget(self.pad)
        self.setLayout(game_layout)
        self.board.chChanged.connect(self.update_bucket)


    def update_bucket(self, next_ch: str, color: QColor):
        # 回合变化后，把下一手更新到棋篓
        self.pad.bucket.update_stone(next_ch, color)

class StoneBucketWidget(QWidget):
    hoverChanged = pyqtSignal(str, QColor)
    """用于显示下一手棋子的棋篓"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.is_black = True
        self.ch = ""
        self.color = None
        self.setFixedSize(80, 80)
    
    def enterEvent(self, event):
        self.hoverChanged.emit(self.ch, self.color)
        super().enterEvent(event)

    def update_stone(self, next_ch: str, color: QColor):
        self.ch = next_ch
        self.color = color
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)

        w, h = self.width(), self.height()

        # 棋篓外框
        rect = QRectF(5, 5, w-10, h-10)
        painter.setPen(QPen(QColor("#7b5b1c"), 4))
        painter.setBrush(QColor("#d9c29c"))   # 淡色木纹
        painter.drawRoundedRect(rect, 12, 12)

        # 没有字时，不画棋子
        if not self.ch:
            return

        # 棋子
        radius = min(w, h) * 0.35

        center = QPointF(w/2, h/2)
        painter.setBrush(self.color)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(center, radius, radius)

        # 汉字
        painter.setPen(TEXT_BLACK if self.is_black else TEXT_RED)
        font = QFont("Microsoft YaHei UI", int(radius*0.9))
        font.setBold(True)
        painter.setFont(font)

        fm = QFontMetrics(font)
        tw = fm.horizontalAdvance(self.ch)
        th = fm.ascent()
        p = QPointF(center.x() - tw/2, center.y() + th/2 - 2)
        painter.drawText(p, self.ch)

class PadWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.next_is_black = True
        self.setFixedWidth(90)  # 边栏宽度
        self.bucket = StoneBucketWidget()
        self.btn_undo = QPushButton("悔棋")
        self.btn_rand = QPushButton("切棋")
        self.btn_set = QPushButton("换棋")
        for b in (self.btn_undo, self.btn_rand, self.btn_set):
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("""
                QPushButton{
                    padding:8px 14px; border-radius:10px; 
                    background:#1f2937; color:#f8fafc; font-weight:600;
                }
                QPushButton:hover{ background:#111827; }
                QPushButton:pressed{ background:#0b1220; }
            """)    

        pad_layout = QVBoxLayout()
        pad_layout.addWidget(self.bucket)
        pad_layout.addStretch(1)      
        pad_layout.addWidget(self.btn_undo)
        pad_layout.addWidget(self.btn_rand)
        pad_layout.addWidget(self.btn_set)

        self.setLayout(pad_layout)

class BoardWidget(QWidget):
    """棋盘与交互"""
    hoverChanged = pyqtSignal(str, QColor)
    turnChanged = pyqtSignal(bool)
    chChanged = pyqtSignal(str, QColor)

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
        self.chChanged.emit(self.next_char, STONE_BLACK if self.is_black_turn else STONE_RED)

        self.preview = None


    def reset(self):
        self.is_black_turn = True
        self.stones.clear()
        self.history.clear()
        self.hover_pos = None
        self.next_char = random_cjk()   # 重置时也重新生成
        self.chChanged.emit(self.next_char, STONE_BLACK if self.is_black_turn else STONE_RED)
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
        self.chChanged.emit(self.next_char, STONE_BLACK if self.is_black_turn else STONE_RED)

        self.update()

    def mouseMoveEvent(self, event):
        pos = event.pos()
        rc = self.pos_to_rc(pos)
        self.hover_pos = rc
        if rc is None :
            self.hoverChanged.emit("", QColor())
            self.update()
            return
        if rc in self.stones:
            self.hoverChanged.emit(self.stones[rc][1], QColor())
            self.update()
            return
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
        self.chChanged.emit(self.next_char, STONE_BLACK if self.is_black_turn else STONE_RED)

        self.update()

    def wheelEvent(self, event):
        if self.preview and self.hover_pos in self.stones:
            QApplication.postEvent(self.preview.explain.viewport(), 
                        QWheelEvent(
                            event.position(),
                            event.globalPosition(),
                            event.pixelDelta(),
                            event.angleDelta(),
                            event.buttons(),
                            event.modifiers(),
                            event.phase(),
                            event.inverted(),
                            event.source()
                        ))
            return
        else:
            # 默认行为（比如缩放棋盘时可用）
            super().wheelEvent(event)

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
        self.setWindowTitle("演棋 · 19*19")
        self.resize(1000, 760)

        # self.sidebar = SideBar()
        self.game_widget = GameWidget()
        self.panel = PreviewPanel()
        self.game_widget.board.preview = self.panel

        game_zone_layout = QVBoxLayout()
        game_zone_layout.addStretch(1)      # 上方拉伸
        game_zone_layout.addWidget(self.game_widget, 1)
        game_zone_layout.addStretch(1) 

        main_layout = QHBoxLayout()
        # main_layout.addWidget(self.sidebar)
        main_layout.addStretch(1)
        main_layout.addLayout(game_zone_layout, 1)
        main_layout.addStretch(1)
        main_layout.addWidget(self.panel)

        main_widget = QWidget()
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

        # 信号连接
        self.game_widget.board.hoverChanged.connect(self.on_hover_changed)
        self.game_widget.pad.bucket.hoverChanged.connect(self.on_hover_changed)
        # self.game_widget.board.turnChanged.connect(self.panel.update_turn)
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
            "演棋（演示版）\n\n"
            "· 19×19 棋盘，黑红轮流落子\n"
            "· 每颗棋子随机一个汉字\n"
            "· 鼠标悬浮空点时，右侧显示落子示意\n"
            "· 右键悔棋\n\n"
            "本示例仅演示界面与交互，不包含围棋吃子判定。"
        )

def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon("Assets/images/logo.png"))
    mw = MainWindow()
    mw.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
