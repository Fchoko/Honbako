import ctypes
import html

from PySide6.QtCore import (
    QEvent, QObject, Qt, Signal,
)
from PySide6.QtWidgets import (
    QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    CardWidget, FluentIcon as FIF, SubtitleLabel, TextEdit,
    TransparentToggleToolButton, TransparentToolButton, isDarkTheme, qconfig,
)

from app.constants import LogCardText
from common import logger


class LogCard(CardWidget):
    """
    任务执行日志卡片组件。

    展示带色彩高亮的运行日志，内置自动滚屏切换与日志清空功能。
    具备最大日志行数缓冲区限制与深浅色模式自适应。
    """

    LOG_RECEIVED = Signal(str, str)  # 用于子线程日志跨线程安全投递到主线程

    _LEVEL_COLORS_LIGHT = {
        "DEBUG": "#0078D4",  # 蓝色
        "INFO": "#107C41",  # 绿色
        "WARNING": "#CA5010",  # 橙色
        "ERROR": "#D13438",  # 红色
        "CRITICAL": "#881798",  # 深紫红
    }  # Fluent 标准日志配色映射（浅色模式）

    _LEVEL_COLORS_DARK = {
        "DEBUG": "#4CC2FF",  # 浅蓝
        "INFO": "#54B054",  # 浅绿
        "WARNING": "#FCE100",  # 浅橙/黄
        "ERROR": "#FF99A4",  # 浅红
        "CRITICAL": "#FF6B6B",  # 亮红
    }  # Fluent 标准日志配色映射（深色模式）

    MAX_LOG_BLOCKS: int = 1500  # 文本框最大缓存日志行数，防止大量输出造成内存爆炸或掉帧

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化日志展示卡片。

        :param parent: 父级 Qt 控件，默认为 None
        """
        super().__init__(parent=parent)

        self._auto_scroll: bool = True  # 控制追加日志后是否自动滚动至末尾
        self._log_history: list[tuple[str, str]] = []  # 缓存历史日志 (msg, level)，用于主题切换时整体重绘

        self._init_ui()
        self._init_listener()

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        初始化日志卡片的界面布局。

        构建日志标题栏、自动滚屏与清空按钮，以及日志文本显示区域。
        """
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        # -------------------- 顶部标题栏 --------------------

        header_widget = QWidget(self)  # 单独使用 QWidget 包装标题栏，固定高度避免被文本区挤压变形
        header_widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.addWidget(SubtitleLabel(LogCardText.TITLE, header_widget))
        header_layout.addStretch(1)

        self.btn_auto_scroll = TransparentToggleToolButton(FIF.SCROLL, header_widget)  # 自动滚屏开关按钮
        self.btn_auto_scroll.setChecked(True)
        self._update_scroll_tooltip(True)
        self.btn_auto_scroll.toggled.connect(self._on_auto_scroll_toggled)

        self.btn_clear = TransparentToolButton(FIF.DELETE, header_widget)  # 清空日志按钮
        self.btn_clear.setToolTip(LogCardText.TIP_CLEAR_LOG)
        self.btn_clear.clicked.connect(self._on_clear_logs)

        header_layout.addWidget(self.btn_auto_scroll)
        header_layout.addWidget(self.btn_clear)
        layout.addWidget(header_widget)

        # -------------------- 文本展示区 --------------------

        self.text_edit = TextEdit(self)  # 使用 TextEdit 以支持带色彩高亮的富文本日志渲染
        self.text_edit.setReadOnly(True)
        self.text_edit.setMinimumHeight(180)

        self.text_edit.setLineWrapMode(TextEdit.LineWrapMode.NoWrap)  # 关闭自动换行，开启横向滚动条，支持整行不折叠输出
        self.text_edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.text_edit.document().setMaximumBlockCount(self.MAX_LOG_BLOCKS)  # 限制文档最大块（行）数，自动清理旧日志

        layout.addWidget(self.text_edit, 1)  # 赋予拉伸权重，占满剩余高度

    # ============================== 监听与信号 ==============================

    def _init_listener(self) -> None:
        """
        初始化跨线程信号连接并注册日志监听器。
        """
        self.LOG_RECEIVED.connect(self._append_log)  # 信号投递到主线程更新 UI
        history = logger.add_listener_with_history(self._handle_logger_broadcast)
        for formatted_msg, level in history:
            self._append_log(formatted_msg, level)  # 首次打开时回放窗口创建前已产生的日志

        try:
            qconfig.themeChanged.connect(self._refresh_logs_theme)  # 监听全局主题切换，实时刷新已打印日志颜色
        except AttributeError:
            pass

        self.destroyed.connect(self._cleanup_listener)  # 通过 destroyed 信号确保子组件销毁时安全注销监听器

    def _cleanup_listener(self) -> None:
        """
        组件销毁时安全注销监听器，防止野指针回调。
        """
        if hasattr(logger, "remove_listener"):
            try:
                logger.remove_listener(self._handle_logger_broadcast)
            except (ValueError, KeyError, AttributeError):
                pass

    def _handle_logger_broadcast(self, msg: str, lvl: str) -> None:
        """
        接收 Logger 广播并将数据通过信号抛回主线程。

        :param msg: 格式化后的日志正文
        :param lvl: 日志级别名称
        """
        self.LOG_RECEIVED.emit(msg, lvl)

    def _append_log(self, formatted_msg: str, level: str) -> None:
        """
        向日志显示区域追加一条格式化富文本日志。

        根据当前应用主题自适应字体颜色，开启自动滚屏时光标紧跟最新行。

        :param formatted_msg: 格式化后的日志消息
        :param level: 日志级别
        """
        # -------------------- 1. 存入历史缓冲区 --------------------

        self._log_history.append((formatted_msg, level))
        if len(self._log_history) > self.MAX_LOG_BLOCKS:
            self._log_history.pop(0)

        # -------------------- 2. 渲染并追加至文本框 --------------------

        dark = isDarkTheme()
        palette = self._LEVEL_COLORS_DARK if dark else self._LEVEL_COLORS_LIGHT
        fallback_color = "#E0E0E0" if dark else "#2B2B2B"
        color = palette.get(level, fallback_color)

        escaped_msg = html.escape(formatted_msg)  # 防注入与符号截断更加健全严密
        html_line = (
            f"<span style='color: {color}; font-family: Consolas, \"Cascadia Mono\", monospace; "
            f"font-size: 13px; line-height: 1.4; white-space: pre;'>{escaped_msg}</span>"
        )  # white-space: pre 保证长文本整行不折叠
        self.text_edit.append(html_line)

        if self._auto_scroll:  # 开启自动滚屏时跳至最新行
            self._scroll_to_bottom()

    def _refresh_logs_theme(self) -> None:
        """
        响应全局主题变更信号，利用历史日志缓存批量刷新已打印日志的配色。
        """
        if not self._log_history:
            return

        dark = isDarkTheme()
        palette = self._LEVEL_COLORS_DARK if dark else self._LEVEL_COLORS_LIGHT
        fallback_color = "#E0E0E0" if dark else "#2B2B2B"

        self.text_edit.clear()
        html_blocks = []

        for formatted_msg, level in self._log_history:
            color = palette.get(level, fallback_color)
            escaped_msg = html.escape(formatted_msg)
            html_blocks.append(
                f"<span style='color: {color}; font-family: Consolas, \"Cascadia Mono\", monospace; "
                f"font-size: 13px; line-height: 1.4; white-space: pre;'>{escaped_msg}</span>"
            )

        self.text_edit.setHtml("<br>".join(html_blocks))  # 一次性写入全部重绘后的富文本行，性能极高且无闪烁

        if self._auto_scroll:
            self._scroll_to_bottom()

    def _scroll_to_bottom(self) -> None:
        """
        平滑将滚动条置于最底部。
        """
        scrollbar = self.text_edit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    # ============================== 交互处理 ==============================

    def _on_auto_scroll_toggled(self, checked: bool) -> None:
        """
        切换日志自动滚屏状态。

        :param checked: 是否开启自动滚屏
        """
        self._auto_scroll = checked
        self._update_scroll_tooltip(checked)

        if checked:  # 恢复自动滚动时瞬间补位到底部
            self._scroll_to_bottom()

    def _update_scroll_tooltip(self, checked: bool) -> None:
        """
        根据滚屏开关状态动态刷新悬浮提示。

        :param checked: 滚屏开关当前是否处于激活状态
        """
        tip = (
            LogCardText.TIP_DISABLE_AUTO_SCROLL
            if checked
            else LogCardText.TIP_ENABLE_AUTO_SCROLL
        )
        self.btn_auto_scroll.setToolTip(tip)

    def _on_clear_logs(self) -> None:
        """
        清空当前日志显示区域。
        """
        self._log_history.clear()
        self.text_edit.clear()
        logger.clear_history()


class LogWindow(QWidget):
    """
    全局通用的外部吸附浮动日志控制台窗口。

    作为独立顶级窗口运行，自动同步主题设置变化，并通过内置事件过滤器与宿主主窗口的移动、缩放保持联动，实现逻辑完全内聚。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化通用浮动日志窗口。

        :param parent: 宿主控件指针（用于生命周期关联绑定）
        """
        super().__init__(parent=None)  # 避免 Win32 强所有者模态锁死

        self._host_window: QWidget | None = parent.window() if parent else None
        self._event_filter_installed: bool = False

        self.setObjectName("LogWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowSystemMenuHint
        )  # 设置无边框窗口标志，使其几何计算逻辑与主窗口完全契合
        self.setWindowTitle("实时执行日志控制台")
        self.resize(360, 640)

        self._apply_win11_rounded_corners()  # 强制赋予系统级平滑圆角

        self._init_ui()
        self._apply_style()  # 初始化应用当前主题样式
        self._init_connections()  # 绑定主题变更监听

    def _init_ui(self) -> None:
        """
        初始化内部布局并内嵌 LogCard。
        """
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        self.log_card = LogCard(self)
        layout.addWidget(self.log_card)

    def _init_connections(self) -> None:
        """
        绑定全局主题变更信号，确保系统主题切换时浮动窗口实时自适应刷新。
        """
        try:
            qconfig.themeChanged.connect(self._apply_style)
        except AttributeError:
            pass

    def _apply_style(self) -> None:
        """
        根据当前深/浅色模式动态渲染日志窗口自身的背景色与边框样式。
        """
        dark = isDarkTheme()
        bg_color = "#202020" if dark else "#F3F3F3"
        border_color = "rgba(255, 255, 255, 0.08)" if dark else "rgba(0, 0, 0, 0.08)"

        self.setStyleSheet(f"""
            QWidget#LogWindow {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 8px;
            }}
        """)

    def _apply_win11_rounded_corners(self) -> None:
        """
        通过 Windows 11 DWM 接口为无边框窗口设置原生圆角。
        """
        try:
            hwnd = int(self.winId())
            dwmwa_window_corner_preference = 33
            dwm_wcp_round = 2  # 2 表示启用标准圆角 (也可以设为 3 表示小圆角)

            dwmapi = getattr(ctypes.windll, "dwmapi", None)  # 安全获取 DLL 中的函数，消除 IDE 找不到引用的静态检查报错
            set_window_attribute = getattr(dwmapi, "DwmSetWindowAttribute", None)

            if set_window_attribute:
                set_window_attribute(
                    hwnd,
                    dwmwa_window_corner_preference,
                    ctypes.byref(ctypes.c_int(dwm_wcp_round)),
                    ctypes.sizeof(ctypes.c_int)
                )
        except (AttributeError, OSError):
            pass  # 非 Win11 或调用失败时自动兼容降级，不影响程序运行

    def sync_position(self, host_widget: QWidget | None = None) -> None:
        """
        精准同步并吸附在宿主主窗口的右侧外部边缘，高度与主窗口严格保持一致。
        """
        if host_widget:
            self._host_window = host_widget.window()

        if self._host_window:
            geo = self._host_window.geometry()
            self.setGeometry(geo.right() + 2, geo.top(), 360, geo.height())

    def showEvent(self, event) -> None:
        """
        窗口显示时，绑定瞬态父级并自动安装宿主窗口事件过滤器。
        """
        super().showEvent(event)
        if self._host_window:
            self.winId()  # 确保底层原生窗口句柄（HWND）已创建
            if self.windowHandle() and self._host_window.windowHandle():
                self.windowHandle().setTransientParent(self._host_window.windowHandle())

            if not self._event_filter_installed:
                self._host_window.installEventFilter(self)
                self._event_filter_installed = True

        self.sync_position()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """
        内聚拦截宿主窗口的移动与调整大小事件，使日志窗口如影随形。
        """
        if obj == self._host_window and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            if self.isVisible():
                self.sync_position()
        return super().eventFilter(obj, event)

    def closeEvent(self, event) -> None:
        """
        窗口关闭事件：确保日志窗口关闭时彻底释放资源，防止内存残留。
        """
        event.accept()

    def hideEvent(self, event) -> None:
        """
        窗口隐藏时卸载事件过滤器。
        """
        super().hideEvent(event)
        if self._host_window and self._event_filter_installed:
            self._host_window.removeEventFilter(self)
            self._event_filter_installed = False

    def toggle(self, host_widget: QWidget | None = None) -> bool:
        """
        切换显示/隐藏状态。

        :param host_widget: 宿主控件
        :return: 切换后是否处于可见状态
        """
        if host_widget:
            self._host_window = host_widget.window()

        if self.isVisible():
            self.hide()
            return False
        else:
            self.show()
            self.sync_position()
            self.raise_()
            self.activateWindow()
            return True
