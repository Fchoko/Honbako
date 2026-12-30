from collections.abc import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QSizePolicy, QWidget,
)
from qfluentwidgets import (
    FlowLayout, FluentIcon as FIF, Flyout, FlyoutAnimationType, FlyoutView, isDarkTheme, TransparentToolButton, qconfig,
)

from app.constants import TagBadgeText


class TagBadge(QWidget):
    """
    Fluent 风格统一微标签徽章组件。

    负责单个分类标签的渲染与生命周期管理，提供只读、删除及点击展开折叠卡片等形态。
    """

    def __init__(
            self,
            text: str,
            is_overflow: bool = False,
            overflow_tags: list[str] | None = None,
            removable: bool = False,
            on_remove: Callable[[str], None] | None = None,
            parent: QWidget | None = None,
    ) -> None:
        """
        初始化微标签组件。

        :param text: 胶囊显示文本（如 "personal" 或 "+3"）
        :param is_overflow: 是否为溢出折叠胶囊模式
        :param overflow_tags: 折叠状态下包含的完整隐藏标签列表
        :param removable: 是否显示尾部移除（×）按钮
        :param on_remove: 点击移除时的回调函数，参数为当前标签文本
        :param parent: 父级 Qt 控件指针
        """
        super().__init__(parent=parent)

        # ---------------- 数据与状态配置 ----------------

        self.tag_text: str = text  # 标签显示文本
        self.is_overflow: bool = is_overflow  # 是否为折叠溢出态
        self.overflow_tags: list[str] = overflow_tags or []  # 隐藏的完整标签列表
        self.removable: bool = removable  # 是否允许删除
        self.on_remove: Callable[[str], None] | None = on_remove  # 删除回调函数

        # ---------------- 基础控件属性 ----------------

        self.setObjectName("TagBadge")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

        # ---------------- 初始化生命周期 ----------------

        self._init_ui()  # 1. 构建各子控件并装配布局
        self._apply_style()  # 2. 根据主题与胶囊形态计算并渲染样式
        self._init_connections()  # 3. 挂载用户交互信号槽与主题联动

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        构建控件骨架并装配布局。
        """
        self.setFixedHeight(26)  # 锁定紧凑行高

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 4 if self.removable else 8, 0)
        layout.setSpacing(4 if self.removable else 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # -------------------- 1. 核心文本展示 --------------------

        self.label = QLabel(self.tag_text, self)
        self.label.setWordWrap(False)  # 严格禁止换行
        self.label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.label)

        # -------------------- 2. 交互态：尾部关闭微按钮 (×) --------------------

        self.btn_close: TransparentToolButton | None = None
        if self.removable:
            self.btn_close = TransparentToolButton(FIF.CLOSE, self)
            self.btn_close.setFixedSize(16, 16)
            self.btn_close.setIconSize(QSize(10, 10))
            self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_close.setToolTip(TagBadgeText.TOOLTIP_REMOVE.format(tag=self.tag_text))
            layout.addWidget(self.btn_close)

        # -------------------- 3. 溢出态：配置悬浮手型 --------------------

        if self.is_overflow and self.overflow_tags:
            self.setCursor(Qt.CursorShape.PointingHandCursor)  # 折叠态展示手型提示可交互展开
            self.setToolTip(TagBadgeText.EXPAND_HINT)

    # ============================== 尺寸计算 ==============================

    def sizeHint(self) -> QSize:
        """
        精确计算当前胶囊所需的推荐几何尺寸，足额预留边距与按钮宽度，杜绝文字裁剪。
        """
        font_metrics = self.fontMetrics()
        text_w = font_metrics.horizontalAdvance(self.tag_text)
        extra_w = 36 if self.removable else 20
        calculated_w = text_w + extra_w
        return QSize(max(calculated_w, 32 if self.removable else 28), 26)

    def minimumSizeHint(self) -> QSize:
        """
        返回最小推荐尺寸，防止在父级表格刷新时被压缩形变。
        """
        return self.sizeHint()

    # ============================== 样式渲染 ==============================

    def _apply_style(self) -> None:
        """
        计算并应用动态色彩与 QSS 样式表。
        """
        dark = isDarkTheme()

        if self.is_overflow:  # 溢出折叠状态：弱化中性灰色基调，降低对主视区内容的干扰
            bg_color = "rgba(255, 255, 255, 0.08)" if dark else "rgba(0, 0, 0, 0.06)"
            text_color = "#999999" if dark else "#666666"
            border_color = "rgba(255, 255, 255, 0.12)" if dark else "rgba(0, 0, 0, 0.10)"
        else:  # 正常标签状态：Fluent 强调蓝半透明基调
            bg_color = "rgba(0, 120, 212, 0.16)" if dark else "rgba(0, 120, 212, 0.08)"
            text_color = "#4cc2ff" if dark else "#005fb8"
            border_color = "rgba(0, 120, 212, 0.32)" if dark else "rgba(0, 120, 212, 0.20)"

        self.setStyleSheet(f"""
            QWidget#TagBadge {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 4px;
            }}
            QLabel {{
                color: {text_color};
                font-size: 12px;
                font-weight: 500;
                background: transparent;
                border: none;
                padding: 0px;
                margin: 0px;
            }}
        """)

    # ============================== 事件与信号槽 ==============================

    def _init_connections(self) -> None:
        """
        挂载事件监听与信号槽。
        """
        if self.btn_close is not None:
            self.btn_close.clicked.connect(self._on_remove_clicked)

        qconfig.themeChanged.connect(self._apply_style)  # 监听全局主题变更信号

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        处理鼠标指针点击事件。

        当组件处于溢出折叠形态（+N）时，点击呼出 Fluent 原生 Flyout 气泡卡片以展开隐藏标签。

        :param event: 鼠标按键输入事件对象指针
        """
        super().mousePressEvent(event)
        if self.is_overflow and self.overflow_tags:
            self._show_overflow_flyout()

    def _on_remove_clicked(self) -> None:
        """
        处理标签移除按钮点击事件。
        """
        if self.on_remove:
            self.on_remove(self.tag_text)

    # ============================== 辅助交互方法 ==============================

    def _show_overflow_flyout(self) -> None:
        """
        构建并呼出 Fluent 原生折叠展开气泡卡片。
        """
        view = FlyoutView(title=TagBadgeText.FLYOUT_TITLE, content="", isClosable=False, parent=self.window())
        view.setFixedWidth(270)

        chips_widget = QWidget(view)  # 构建承载折叠标签的流式排布容器
        flow_layout = FlowLayout(chips_widget, needAni=False)
        flow_layout.setContentsMargins(0, 0, 0, 0)
        flow_layout.setSpacing(6)

        for tag in self.overflow_tags:  # 循环实例化基础只读 TagBadge 填入流式布局
            flow_layout.addWidget(TagBadge(tag, removable=False, parent=chips_widget))

        view.addWidget(chips_widget)  # 将流式容器挂载至 FlyoutView 内置布局中

        Flyout.make(
            view=view,
            target=self,
            parent=self.window(),
            aniType=FlyoutAnimationType.PULL_UP,
            isDeleteOnClose=True,
        )  # 构建并呼出气泡浮窗
