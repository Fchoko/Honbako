import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from qfluentwidgets import CompactSpinBox, FluentIcon as FIF, SettingCard

from app.components.settings.base_setting_group import BaseSettingGroup
from app.constants import PerformanceGroupText
from common import config


class PerformanceGroup(BaseSettingGroup):
    """
    运行与性能设置组组件。

    继承 BaseSettingGroup 统一管理设置卡片生命周期。
    基于当前设备物理/逻辑 CPU 核心数动态计算并发上限，并严格双向同步至 AppSettings。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化性能设置卡片组。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        self.cpu_count: int = os.cpu_count() or 4  # 动态获取当前设备 CPU 核心数
        self.max_cores_limit: int = max(4, self.cpu_count)

        super().__init__(PerformanceGroupText.GROUP_TITLE, parent=parent)

        self.setObjectName("PerformanceGroup")  # 避免被导航窗口添加时因 objectName 为空报错

    # ============================== UI 构建 ==============================

    def _init_cards(self) -> None:
        """
        构建并发线程调节卡片并配置 SpinBox 布局与上限范围。
        """
        content_text = PerformanceGroupText.CARD_THREADS_CONTENT.format(
            max_cores=self.max_cores_limit,
            cpu_count=self.cpu_count,
        )  # 根据当前设备 CPU 核心数动态生成说明文本

        self.card_threads = SettingCard(
            FIF.SPEED_HIGH,
            PerformanceGroupText.CARD_THREADS_TITLE,
            content_text,
            parent=self,
        )

        self.spin_threads = CompactSpinBox(self.card_threads)  # 限定最大并发线程数
        self.spin_threads.setRange(1, self.max_cores_limit)
        self.spin_threads.setFixedWidth(100)
        self.spin_threads.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.spin_threads.setEnabled(True)  # 允许保存并调整配置；任务调度暂不读取该值
        self.spin_threads.setToolTip(PerformanceGroupText.CARD_THREADS_TOOLTIP)

        self.setup_card_action(self.card_threads, self.spin_threads)  # 调用基类方法装配右侧控件

    # ============================== 状态恢复 ==============================

    def _load_cached_state(self) -> None:
        """
        从 AppSettings 中读取并恢复最大并发线程数。

        未找到有效配置时默认使用 4 个线程。
        """
        saved_threads: int = getattr(
            config.settings, "general_max_threads", min(4, self.cpu_count)
        )  # 历史配置不存在时默认使用 4 个线程

        valid_threads = min(
            max(1, saved_threads), self.max_cores_limit,
        )  # 防止历史配置超出当前设备上限
        self.spin_threads.setValue(valid_threads)

    # ============================== 信号连接 ==============================

    def _init_connections(self) -> None:
        """
        绑定用户交互信号槽。
        """
        self.spin_threads.valueChanged.connect(self._on_threads_changed)

    # ============================== 事件处理 ==============================

    @staticmethod
    def _on_threads_changed(value: int) -> None:
        """
        响应线程数微调，读取数值并持久化到配置。

        :param value: 当前选定的线程数
        """
        config.update_setting("general_max_threads", value)
