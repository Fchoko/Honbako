from PySide6.QtWidgets import QWidget
from cdfuc import PathFuc
from qfluentwidgets import (
    ComboBox, CompactDoubleSpinBox, CompactSpinBox, FluentIcon as FIF, SettingCard,
)

from app.components.settings.base_setting_group import BaseSettingGroup
from app.constants import LoggingGroupText
from common import config, logger


class LoggingGroup(BaseSettingGroup):
    """
    日志与诊断设置组组件。

    继承 BaseSettingGroup 统一管理设置卡片生命周期。
    统一维护全局日志过滤等级、去重抑制时间、落盘开关，以及提供快捷打开日志目录功能。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化日志与诊断设置组。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(LoggingGroupText.GROUP_TITLE, parent=parent)

        self.setObjectName("LoggingGroup")

    # ============================== UI 构建 ==============================

    def _init_cards(self) -> None:
        """
        构建日志设置卡片并装配至当前组。
        """
        # -------------------- 1. 日志详细程度 --------------------

        self.card_log_level = SettingCard(
            icon=FIF.LABEL,
            title=LoggingGroupText.CARD_LOG_LEVEL_TITLE,
            content=LoggingGroupText.CARD_LOG_LEVEL_CONTENT,
            parent=self,
        )

        self.combo_log_level = ComboBox(self.card_log_level)
        self.combo_log_level.setMinimumWidth(190)

        level_options = [
            (LoggingGroupText.LOG_LEVEL_DEBUG, "DEBUG"),
            (LoggingGroupText.LOG_LEVEL_INFO, "INFO"),
            (LoggingGroupText.LOG_LEVEL_WARNING, "WARNING"),
            (LoggingGroupText.LOG_LEVEL_ERROR, "ERROR"),
            (LoggingGroupText.LOG_LEVEL_CRITICAL, "CRITICAL"),
        ]
        for text, key in level_options:  # 显示文本与配置键值分离
            self.combo_log_level.addItem(text, userData=key)

        self.setup_card_action(self.card_log_level, self.combo_log_level)

        # -------------------- 2. 重复日志抑制缓冲时间 --------------------

        self.card_dedup_time = SettingCard(
            icon=FIF.HISTORY,
            title=LoggingGroupText.CARD_DEDUP_TIME_TITLE,
            content=LoggingGroupText.CARD_DEDUP_TIME_CONTENT,
            parent=self,
        )

        self.spin_dedup_time = CompactDoubleSpinBox(self.card_dedup_time)
        self.spin_dedup_time.setMinimumWidth(120)
        self.spin_dedup_time.setDecimals(1)
        self.spin_dedup_time.setSingleStep(0.5)
        self.spin_dedup_time.setRange(0.0, 60.0)

        self.setup_card_action(self.card_dedup_time, self.spin_dedup_time)

        # -------------------- 3. 历史日志数量 --------------------

        self.card_max_history = SettingCard(
            icon=FIF.HISTORY,
            title=LoggingGroupText.CARD_MAX_HISTORY_TITLE,
            content=LoggingGroupText.CARD_MAX_HISTORY_CONTENT,
            parent=self,
        )
        self.spin_max_history = CompactSpinBox(self.card_max_history)
        self.spin_max_history.setRange(0, 100000)
        self.spin_max_history.setSingleStep(100)
        self.spin_max_history.setMinimumWidth(120)
        self.setup_card_action(self.card_max_history, self.spin_max_history)

        # -------------------- 4. 保存日志到本地文件 --------------------

        self.card_save_log = self.add_switch_card(
            icon=FIF.SAVE,
            title=LoggingGroupText.CARD_SAVE_LOG_TITLE,
            content=LoggingGroupText.CARD_SAVE_LOG_CONTENT,
        )

        # -------------------- 5. 打开日志目录 --------------------

        self.card_open_dir = self.add_push_card(
            btn_text=LoggingGroupText.BTN_OPEN_DIR,
            icon=FIF.FOLDER,
            title=LoggingGroupText.CARD_OPEN_DIR_TITLE,
            content=LoggingGroupText.CARD_OPEN_DIR_CONTENT,
        )

    # ============================== 状态恢复 ==============================

    def _load_cached_state(self) -> None:
        """
        从 AppSettings 中读取配置并恢复界面各控件状态。
        """
        # -------------------- 1. 恢复日志级别 --------------------

        saved_level: str = getattr(config.settings, "general_log_level", "INFO").upper()
        idx = self.combo_log_level.findData(saved_level)
        if idx != -1:
            self.combo_log_level.setCurrentIndex(idx)

        # -------------------- 2. 恢复去重时间 --------------------

        saved_dedup: float = getattr(config.settings, "general_dedup_time", 5.0)
        self.spin_dedup_time.setValue(float(saved_dedup))

        # -------------------- 3. 恢复历史日志数量 --------------------

        saved_history: int = getattr(config.settings, "general_max_history", 1000)
        self.spin_max_history.setValue(int(saved_history))

        # -------------------- 4. 恢复保存文件开关 --------------------

        save_log: bool = getattr(config.settings, "general_save_log", True)
        self.card_save_log.setChecked(save_log)

    # ============================== 信号连接 ==============================

    def _init_connections(self) -> None:
        """
        绑定用户交互信号槽。
        """
        self.combo_log_level.currentIndexChanged.connect(self._on_log_level_changed)
        self.spin_dedup_time.valueChanged.connect(self._on_dedup_time_changed)
        self.spin_max_history.valueChanged.connect(self._on_max_history_changed)
        self.card_save_log.checkedChanged.connect(self._on_save_log_changed)
        self.card_open_dir.clicked.connect(self._open_log_directory)

    # ============================== 事件处理 ==============================

    def _on_log_level_changed(self) -> None:
        """
        响应日志级别下拉框变化并同步持久化配置与当前 logger。
        """
        selected_level = self.combo_log_level.currentData()
        if not selected_level:
            return

        config.update_setting("general_log_level", selected_level)  # 保存配置，使程序下次启动时恢复当前选择

        try:  # 直接修改运行中的 logger，使设置无需重启程序即可生效
            logger.set_level(selected_level)
        except (ValueError, AttributeError):  # logger 当前实现不支持动态调整时，不影响配置保存
            pass

    @staticmethod
    def _on_dedup_time_changed(value: float) -> None:
        """
        响应日志去重时间窗口变化。

        :param value: 日志去重时间窗口，单位为秒
        """
        val = float(value)
        config.update_setting("general_dedup_time", val)  # 持久化当前设置，保证下次启动时可以恢复

        try:
            logger.set_dedup_time(val)  # 动态更新当前 logger 使用的去重窗口
        except (ValueError, AttributeError):
            pass

    @staticmethod
    def _on_save_log_changed(checked: bool) -> None:
        """
        响应日志落盘开关变化。

        :param checked: 是否启用日志文件落盘
        """
        config.update_setting("general_save_log", checked)  # 保存配置，供后续程序启动时恢复

        try:  # 动态修改当前 logger 的文件保存策略
            logger.set_save_log(checked)
        except (ValueError, AttributeError):
            pass

    @staticmethod
    def _on_max_history_changed(value: int) -> None:
        """
        响应历史日志缓存数量变化。

        :param value: 历史日志最大保留条数
        """
        config.update_setting("general_max_history", value)  # 持久化当前设置，保证下次启动时可以恢复

        try:  # 动态调整运行中的 logger 缓存上限，避免重启生效
            logger.set_max_history(value)
        except (ValueError, AttributeError):
            pass

    @staticmethod
    def _open_log_directory() -> None:
        """
        调用系统文件管理器打开日志目录。
        """
        target_dir = getattr(config, "LOG_DIR", "logs")
        PathFuc.utility.open(target_dir)
