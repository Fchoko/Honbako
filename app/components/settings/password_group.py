from pathlib import Path

from PySide6.QtWidgets import QWidget
from cdfuc import PathFuc
from qfluentwidgets import (
    FluentIcon as FIF, InfoBar, InfoBarPosition, MessageBox,
)

from app.components.settings.base_setting_group import BaseSettingGroup
from app.constants import PasswordGroupText
from common import config
from services import pw_service


class PasswordGroup(BaseSettingGroup):
    """
    密码本与凭据维护设置组组件。

    继承 BaseSettingGroup 统一管理设置卡片生命周期。
    统一维护新密码自动学习收录开关、默认标签策略、命中频次重置，以及快捷定位密码本配置文件的能力。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化密码本与凭据设置组。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(PasswordGroupText.GROUP_TITLE, parent=parent)

        self.setObjectName("PasswordGroup")

    # ============================== UI 构建 ==============================

    def _init_cards(self) -> None:
        """
        构建密码维护设置卡片并装配至卡片组。
        """
        # -------------------- 1. 单条录入默认标签 --------------------

        self.card_tag_single, self.input_tag_single = self.add_line_edit_card(
            icon=FIF.TAG,
            title=PasswordGroupText.CARD_DEFAULT_TAG_SINGLE_TITLE,
            content=PasswordGroupText.CARD_DEFAULT_TAG_SINGLE_CONTENT,
            placeholder=PasswordGroupText.PLACEHOLDER_DEFAULT_TAG_SINGLE,
            fixed_width=160,
        )

        # -------------------- 2. 批量导入默认标签 --------------------

        self.card_tag_batch, self.input_tag_batch = self.add_line_edit_card(
            icon=FIF.FOLDER_ADD,
            title=PasswordGroupText.CARD_DEFAULT_TAG_BATCH_TITLE,
            content=PasswordGroupText.CARD_DEFAULT_TAG_BATCH_CONTENT,
            placeholder=PasswordGroupText.PLACEHOLDER_DEFAULT_TAG_BATCH,
            fixed_width=160,
        )

        # -------------------- 3. 自动收录默认标签 --------------------

        self.card_tag_auto, self.input_tag_auto = self.add_line_edit_card(
            icon=FIF.TRAIN,
            title=PasswordGroupText.CARD_DEFAULT_TAG_AUTO_TITLE,
            content=PasswordGroupText.CARD_DEFAULT_TAG_AUTO_CONTENT,
            placeholder=PasswordGroupText.PLACEHOLDER_DEFAULT_TAG_AUTO,
            fixed_width=160,
        )

        # -------------------- 4. 重置密码命中统计 --------------------

        self.card_reset_hits = self.add_push_card(
            btn_text=PasswordGroupText.BTN_RESET_HITS,
            icon=FIF.BROOM,
            title=PasswordGroupText.CARD_RESET_HITS_TITLE,
            content=PasswordGroupText.CARD_RESET_HITS_CONTENT,
        )

        # -------------------- 5. 打开密码本配置文件所在目录 --------------------

        self.card_open_dir = self.add_push_card(
            btn_text=PasswordGroupText.BTN_OPEN_DIR,
            icon=FIF.FOLDER,
            title=PasswordGroupText.CARD_OPEN_DIR_TITLE,
            content=PasswordGroupText.CARD_OPEN_DIR_CONTENT,
        )

    # ============================== 状态恢复 ==============================

    def _load_cached_state(self) -> None:
        """
        从 AppSettings 中读取配置并恢复界面各控件状态。
        """
        default_single: str = getattr(config.settings, "general_pwd_default_tag_single", "manual")
        self.input_tag_single.setText(default_single)

        default_batch: str = getattr(config.settings, "general_pwd_default_tag_batch", "batch")
        self.input_tag_batch.setText(default_batch)

        default_auto: str = getattr(config.settings, "general_pwd_default_tag_auto", "auto")
        self.input_tag_auto.setText(default_auto)

    # ============================== 信号连接 ==============================

    def _init_connections(self) -> None:
        """
        绑定用户交互信号槽，确保在界面初次赋值完成后接入。
        """
        self.input_tag_single.editingFinished.connect(self._on_default_tag_single_changed)
        self.input_tag_batch.editingFinished.connect(self._on_default_tag_batch_changed)
        self.input_tag_auto.editingFinished.connect(self._on_default_tag_auto_changed)
        self.card_reset_hits.clicked.connect(self._on_reset_hits_clicked)
        self.card_open_dir.clicked.connect(self._open_passwords_directory)

    # ============================== 事件处理 ==============================

    def _on_default_tag_single_changed(self) -> None:
        """
        响应单条录入默认标签变更并持久化。
        """
        raw_val = self.input_tag_single.text().strip()
        val = raw_val or "manual"
        if val != raw_val:
            self.input_tag_single.setText(val)
        config.update_setting("general_pwd_default_tag_single", val)

    def _on_default_tag_batch_changed(self) -> None:
        """
        响应批量导入默认标签变更并持久化。
        """
        raw_val = self.input_tag_batch.text().strip()
        val = raw_val or "batch"
        if val != raw_val:
            self.input_tag_batch.setText(val)
        config.update_setting("general_pwd_default_tag_batch", val)

    def _on_default_tag_auto_changed(self) -> None:
        """
        响应自动收录默认标签变更并持久化。
        """
        raw_val = self.input_tag_auto.text().strip()
        val = raw_val or "auto"
        if val != raw_val:
            self.input_tag_auto.setText(val)
        config.update_setting("general_pwd_default_tag_auto", val)

    def _on_reset_hits_clicked(self) -> None:
        """
        响应清空命中统计按钮点击。

        弹出模态确认对话框以防手误，用户二次确认后重置密码本命中计数并弹窗提示。
        """
        dialog = MessageBox(
            PasswordGroupText.DIALOG_CONFIRM_TITLE,
            PasswordGroupText.DIALOG_CONFIRM_CONTENT,
            self.window(),
        )
        dialog.yesButton.setText(PasswordGroupText.BTN_DIALOG_CONFIRM)
        dialog.cancelButton.setText(PasswordGroupText.BTN_DIALOG_CANCEL)

        if dialog.exec():
            pw_service.reset()

            InfoBar.success(
                title=PasswordGroupText.NOTIFY_RESET_SUCCESS_TITLE,
                content=PasswordGroupText.NOTIFY_RESET_SUCCESS_CONTENT,
                parent=self.window(),
                position=InfoBarPosition.TOP,
                duration=3000,
            )

    @staticmethod
    def _open_passwords_directory() -> None:
        """
        调用系统文件管理器打开密码本 YAML 所在的父级目录。
        """
        target_path: Path = getattr(pw_service, "path", None) or config.DATABASE_FILE
        target_dir = target_path.parent if target_path.is_file() else target_path
        PathFuc.utility.open(str(target_dir))
