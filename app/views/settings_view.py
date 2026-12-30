from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from qfluentwidgets import (
    ExpandLayout, ScrollArea, SmoothScrollDelegate, TitleLabel,
)

from app.components import (
    ArchiveGroup, LoggingGroup, PasswordGroup, PerformanceGroup, PersonalizationGroup,
)
from app.constants import SettingsViewText


class SettingsView(ScrollArea):
    """
    应用程序主设置界面。

    集成外观个性化、性能并发、密码凭据与日志诊断四大核心配置卡片组，采用透明滚动区域与弹性自适应布局，支持平滑滚动与深浅色模式自适应。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化设置主界面。

        :param parent: 父级 Qt 控件指针
        """
        super().__init__(parent=parent)

        self.setObjectName("SettingsView")

        self._init_ui()  # 初始化滚动视口、容器及页面标题
        self._init_groups()  # 创建并装配各功能设置组

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        初始化设置页面基础界面。

        配置滚动区域的滚动策略、透明背景以及内部弹性布局，并创建设置页面顶部标题。
        """
        # -------------------- 滚动区域属性 --------------------

        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # 设置页面仅允许垂直滚动，避免窗口较窄时出现横向滚动条
        self.setWidgetResizable(True)
        self.enableTransparentBackground()  # 开启 ScrollArea 自身的透明支持
        self.viewport().setStyleSheet("background: transparent;")  # 确保视口视窗彻底透明

        self.scroll_delegate = SmoothScrollDelegate(self)  # 启用 Fluent 风格平滑滚动

        # -------------------- 内部页面容器 --------------------

        self.container = QWidget(self)  # 所有设置卡片组统一挂载到内部容器
        self.container.setObjectName("settingsContainer")
        self.container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)  # 允许普通 QWidget 响应并绘制样式表
        self.container.setStyleSheet("background: transparent;")  # 将内部容器底色保持透明，交由外层主窗口的 Fluent 背景自适应驱动

        self.layout_expand = ExpandLayout(self.container)
        self.layout_expand.setContentsMargins(36, 28, 36, 36)  # 设置内容内边距
        self.layout_expand.setSpacing(28)  # 各卡片组垂直间距

        # -------------------- 页面标题 --------------------

        self.label_title = TitleLabel(SettingsViewText.PAGE_TITLE, self.container)
        self.layout_expand.addWidget(self.label_title)

        self.setWidget(self.container)  # 将内部容器作为滚动区域内容组件

    def _init_groups(self) -> None:
        """
        初始化并装配设置页面中的功能设置组。

        按照“外观个性化 → 运行与性能 → 归档与执行 → 密码与凭据 → 日志与诊断”的顺序装配各设置卡片组。
        """
        self.group_personalization = PersonalizationGroup(self.container)  # 外观与个性化
        self.layout_expand.addWidget(self.group_personalization)

        self.group_performance = PerformanceGroup(self.container)  # 运行与性能
        self.layout_expand.addWidget(self.group_performance)

        self.group_archive = ArchiveGroup(self.container)  # 归档与执行
        self.layout_expand.addWidget(self.group_archive)

        self.group_password = PasswordGroup(self.container)  # 密码与凭据维护
        self.layout_expand.addWidget(self.group_password)

        self.group_logging = LoggingGroup(self.container)  # 日志与诊断
        self.layout_expand.addWidget(self.group_logging)
