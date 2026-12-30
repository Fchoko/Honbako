from PySide6.QtWidgets import QWidget
from qfluentwidgets import ComboBox, FluentIcon as FIF, SettingCard

from app.components.settings.base_setting_group import BaseSettingGroup
from app.constants import ArchiveGroupText
from common import config


class ArchiveGroup(BaseSettingGroup):
    """
    归档与执行设置组组件。

    继承 BaseSettingGroup 统一管理设置卡片生命周期。
    负责管理默认归档引擎选择、任务启动自动折叠面板以及解压成功密码自动收录开关。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化归档与执行设置卡片组。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(ArchiveGroupText.GROUP_TITLE, parent=parent)

        self.setObjectName("ArchiveGroup")  # 避免被导航窗口添加时因 objectName 为空报错

    # ============================== UI 构建 ==============================

    def _init_cards(self) -> None:
        """
        构建默认归档引擎 ComboBox 卡片，以及自动折叠、自动收录密码 Switch 开关卡片。
        """
        # -------------------- 1. 默认归档引擎选择卡片 --------------------

        self.card_engine = SettingCard(
            icon=FIF.ZIP_FOLDER,
            title=ArchiveGroupText.CARD_ENGINE_TITLE,
            content=ArchiveGroupText.CARD_ENGINE_CONTENT,
            parent=self,
        )
        self.combo_engine = ComboBox(self.card_engine)
        self.combo_engine.setMinimumWidth(160)

        engine_options = [
            (ArchiveGroupText.ENGINE_BZ, "bz"),
            (ArchiveGroupText.ENGINE_7Z, "7z"),
        ]  # 界面文案与底层配置解耦
        for text, key in engine_options:
            self.combo_engine.addItem(text, userData=key)

        self.setup_card_action(self.card_engine, self.combo_engine)  # 调用基类方法装配右侧控件

        # -------------------- 2. 任务启动时自动折叠高级选项开关卡片 --------------------

        self.card_collapse = self.add_switch_card(
            icon=FIF.MINIMIZE,
            title=ArchiveGroupText.CARD_COLLAPSE_TITLE,
            content=ArchiveGroupText.CARD_COLLAPSE_CONTENT,
        )

        # -------------------- 3. 自动收录成功密码开关卡片 --------------------

        self.card_record_pwd = self.add_switch_card(
            icon=FIF.TAG,
            title=ArchiveGroupText.CARD_RECORD_PWD_TITLE,
            content=ArchiveGroupText.CARD_RECORD_PWD_CONTENT,
        )

    # ============================== 状态恢复 ==============================

    def _load_cached_state(self) -> None:
        """
        从 AppSettings 中读取持久化配置并恢复界面状态。
        """
        # -------------------- 恢复默认归档引擎 --------------------

        saved_engine: str = getattr(config.settings, "general_archive_engine", "bz")
        idx = self.combo_engine.findData(saved_engine)
        if idx != -1:
            self.combo_engine.setCurrentIndex(idx)

        # -------------------- 恢复自动折叠开关 --------------------

        auto_collapse: bool = getattr(config.settings, "general_auto_collapse_options", True)
        self.card_collapse.setChecked(auto_collapse)

        # -------------------- 恢复自动收录密码开关 --------------------

        auto_record: bool = getattr(config.settings, "general_auto_record_pwd", True)
        self.card_record_pwd.setChecked(auto_record)

    # ============================== 信号连接 ==============================

    def _init_connections(self) -> None:
        """
        绑定用户交互信号槽。
        """
        self.combo_engine.currentIndexChanged.connect(self._on_engine_changed)
        self.card_collapse.checkedChanged.connect(self._on_collapse_changed)
        self.card_record_pwd.checkedChanged.connect(self._on_record_pwd_changed)

    # ============================== 事件处理 ==============================

    def _on_engine_changed(self) -> None:
        """
        响应归档引擎下拉框变更，持久化到配置。
        """
        engine_key = self.combo_engine.currentData()
        if not engine_key:
            return
        config.update_setting("general_archive_engine", engine_key)

    @staticmethod
    def _on_collapse_changed(checked: bool) -> None:
        """
        响应自动折叠开关切换，持久化到配置。

        :param checked: 是否开启自动折叠
        """
        config.update_setting("general_auto_collapse_options", checked)

    @staticmethod
    def _on_record_pwd_changed(checked: bool) -> None:
        """
        响应自动收录密码开关切换，持久化到配置。

        :param checked: 是否开启自动收录
        """
        config.update_setting("general_auto_record_pwd", checked)
