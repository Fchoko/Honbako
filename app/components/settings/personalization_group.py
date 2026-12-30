from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFileDialog, QSlider, QWidget
from cdfuc import PathFuc
from qfluentwidgets import (
    ColorPickerButton, ComboBox, FluentIcon as FIF, InfoBar, InfoBarPosition,
    PushSettingCard, SettingCard, Theme, setTheme, setThemeColor,
)

from app.components.settings.base_setting_group import BaseSettingGroup
from app.constants import PersonalizationGroupText, ThemeConstants
from common import config, logger


class PersonalizationGroup(BaseSettingGroup):
    """
    外观与个性化设置组组件。

    继承 BaseSettingGroup 统一管理设置卡片生命周期。
    统一维护 Fluent 主题视觉效果，并双向同步至 AppSettings。
    """

    wallpaperChanged = Signal(str, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化个性化设置卡片组。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(PersonalizationGroupText.GROUP_TITLE, parent=parent)

        self.setObjectName("PersonalizationGroup")

    # ============================== UI 构建 ==============================

    def _init_cards(self) -> None:
        """
        构建主题模式与强调色设置卡片。

        主题模式使用 ComboBox 提供 Light、Dark、Auto 三种选项，强调色使用 ColorPickerButton 提供自定义颜色选择。
        """
        # -------------------- 1. 主题模式切换 --------------------

        self.card_theme = SettingCard(
            icon=FIF.BRUSH,
            title=PersonalizationGroupText.CARD_THEME_TITLE,
            content=PersonalizationGroupText.CARD_THEME_CONTENT,
            parent=self,
        )
        self.combo_theme = ComboBox(self.card_theme)
        self.combo_theme.setMinimumWidth(160)

        theme_options = [
            (PersonalizationGroupText.THEME_LIGHT, "Light"),
            (PersonalizationGroupText.THEME_DARK, "Dark"),
            (PersonalizationGroupText.THEME_AUTO, "Auto"),
        ]  # 界面显示文案与配置存储值解耦
        for text, key in theme_options:
            self.combo_theme.addItem(text, userData=key)
        self.combo_theme.addItem(PersonalizationGroupText.THEME_IMAGE, userData="Image")

        self.setup_card_action(self.card_theme, self.combo_theme)  # 调用基类方法装配右侧控件

        # -------------------- 2. 主题强调色选择 --------------------

        self.card_theme_color = SettingCard(
            icon=FIF.PALETTE,
            title=PersonalizationGroupText.CARD_COLOR_TITLE,
            content=PersonalizationGroupText.CARD_COLOR_CONTENT,
            parent=self,
        )

        self.color_button = ColorPickerButton(
            QColor("#0078D4"),
            PersonalizationGroupText.CARD_COLOR_TITLE,
            self.card_theme_color,
            enableAlpha=False,
        )  # 占位初始化取色器，具体颜色值由 _load_cached_state 载入
        self.color_button.setFixedSize(96, 32)

        self.setup_card_action(self.card_theme_color, self.color_button)  # 将颜色选择按钮挂载到设置卡片右侧操作区域

        # -------------------- 3. 界面背景图片 --------------------

        self.card_wallpaper = PushSettingCard(
            PersonalizationGroupText.BTN_SELECT_WALLPAPER,
            FIF.PHOTO,
            PersonalizationGroupText.CARD_WALLPAPER_TITLE,
            PersonalizationGroupText.CARD_WALLPAPER_CONTENT,
            parent=self,
        )
        self.addSettingCard(self.card_wallpaper)  # 直接走 SettingCardGroup 原生注册，适配内置按钮卡片布局

        # -------------------- 4. 图片背景柔化 --------------------

        self.card_wallpaper_overlay = SettingCard(
            icon=FIF.BRUSH,
            title=PersonalizationGroupText.CARD_WALLPAPER_OVERLAY_TITLE,
            content=PersonalizationGroupText.CARD_WALLPAPER_OVERLAY_CONTENT,
            parent=self,
        )
        self.slider_wallpaper_overlay = QSlider(Qt.Orientation.Horizontal, self.card_wallpaper_overlay)
        self.slider_wallpaper_overlay.setRange(0, 70)  # 上限设为 70%，保留底层壁纸可见度避免遮罩过死
        self.slider_wallpaper_overlay.setFixedWidth(150)
        self.setup_card_action(self.card_wallpaper_overlay, self.slider_wallpaper_overlay)  # 挂载遮罩强度滑块

    # ============================== 状态恢复 ==============================

    def _load_cached_state(self) -> None:
        """
        从 AppSettings 中读取持久化配置并恢复界面状态。

        将读取到的主题模式与强调色应用至当前 Fluent 界面。
        """
        # -------------------- 1. 恢复主题模式 --------------------

        saved_theme: str = getattr(config.settings, "general_theme", "Auto")
        idx = self.combo_theme.findData(saved_theme)  # 根据配置值定位 ComboBox 对应选项
        if idx != -1:
            self.combo_theme.setCurrentIndex(idx)

        theme_mode = "Light" if saved_theme == "Image" else saved_theme
        setTheme(ThemeConstants.CONFIG_TO_THEME.get(theme_mode, Theme.AUTO))  # 图片主题固定使用浅色控件，保持文字对比度

        # -------------------- 2. 恢复壁纸与遮罩 --------------------

        saved_image = getattr(config.settings, "general_theme_image", "")
        if saved_image and Path(saved_image).is_file():
            try:
                original_path = saved_image  # 保留迁移前路径，用于判断是否发生目录变更及清理旧图
                saved_image = str(self._copy_wallpaper_to_data(saved_image))  # 迁移至托管目录，避免依赖外部原图路径
                if Path(original_path).resolve() != Path(saved_image).resolve():
                    config.update_setting("general_theme_image", saved_image)
                    self._remove_previous_managed_wallpaper(original_path, saved_image)
            except OSError as error:
                logger.warning(
                    PersonalizationGroupText.LOG_WALLPAPER_COPY_FAILED.format(error=error)
                )  # 迁移失败不阻断启动，降级继续使用原路径

        self.card_wallpaper.contentLabel.setText(
            Path(saved_image).name if saved_image else PersonalizationGroupText.CARD_WALLPAPER_CONTENT
        )  # 有图片时展示文件名，否则回退默认说明
        self.card_wallpaper.setToolTip(saved_image)  # 悬停展示完整路径，便于排查定位

        self.slider_wallpaper_overlay.setValue(int(getattr(config.settings, "general_theme_image_overlay", 30)))
        self.card_wallpaper_overlay.contentLabel.setText(
            PersonalizationGroupText.WALLPAPER_OVERLAY_FORMAT.format(value=self.slider_wallpaper_overlay.value())
        )  # 同步背景遮罩比例说明

        # -------------------- 3. 恢复强调色 --------------------

        saved_color: str = getattr(config.settings, "general_theme_color", "#0078D4")
        color = QColor(saved_color)

        if color.isValid():  # 仅在配置颜色有效时更新按钮显示与全局色
            self.color_button.setColor(color)
            setThemeColor(color)

    # ============================== 信号连接 ==============================

    def _init_connections(self) -> None:
        """
        绑定用户交互信号槽。
        """
        self.combo_theme.currentIndexChanged.connect(self._on_theme_changed)  # 主题模式切换
        self.color_button.colorChanged.connect(self._on_color_changed)  # 强调色变更
        self.card_wallpaper.clicked.connect(self._select_wallpaper)  # 触发背景图选择对话框
        self.slider_wallpaper_overlay.valueChanged.connect(self._on_wallpaper_overlay_changed)  # 遮罩滑块实时联动

    # ============================== 事件处理 ==============================

    def _on_theme_changed(self) -> None:
        """
        响应主题模式下拉框变更。

        更新当前 Fluent 运行时主题并持久化到配置。
        """
        theme_str = self.combo_theme.currentData()
        if not theme_str:
            return

        theme_mode = "Light" if theme_str == "Image" else theme_str
        setTheme(ThemeConstants.CONFIG_TO_THEME.get(theme_mode, Theme.AUTO))  # 图片主题固定使用浅色控件，保持文字对比度
        config.update_setting("general_theme", theme_str)  # 持久化主题设置，使下次启动时恢复
        self.wallpaperChanged.emit(
            getattr(config.settings, "general_theme_image", "") if theme_str == "Image" else "",
            int(getattr(config.settings, "general_theme_image_overlay", 30)),
        )  # 通知主窗口/背景层刷新壁纸状态（非 Image 模式传空路径清空背景）

    def _select_wallpaper(self) -> None:
        """
        选择背景图片并将主题切换为图片模式。

        弹出文件选择框导入图片至程序托管目录，更新卡片显示与配置，并联动切换主题。
        """
        path, _ = QFileDialog.getOpenFileName(
            self,
            PersonalizationGroupText.CARD_WALLPAPER_TITLE,
            "",
            PersonalizationGroupText.WALLPAPER_FILE_FILTER,
        )  # 打开系统文件选择器筛选支持的图片格式
        if not path:
            return

        old_path = getattr(config.settings, "general_theme_image", "")
        try:
            local_path = self._copy_wallpaper_to_data(path)  # 复制到程序数据目录，隔离外部文件变动
            config.update_setting("general_theme_image", str(local_path))
        except OSError as error:
            InfoBar.error(
                title=PersonalizationGroupText.WALLPAPER_SAVE_FAILED_TITLE,
                content=str(error),
                parent=self,
                position=InfoBarPosition.TOP,
                duration=4000,
            )  # 写入失败时给出顶部错误提示并中止后续状态切换
            return

        self._remove_previous_managed_wallpaper(old_path, str(local_path))  # 仅清理旧托管壁纸，保留用户原图
        self.card_wallpaper.contentLabel.setText(local_path.name)  # 更新卡片显示为新壁纸文件名
        self.card_wallpaper.setToolTip(str(local_path))  # 同步悬停完整路径

        if self.combo_theme.currentData() != "Image":
            self.combo_theme.setCurrentIndex(self.combo_theme.findData("Image"))
        else:
            config.update_setting("general_theme", "Image")
            self.wallpaperChanged.emit(str(local_path), self.slider_wallpaper_overlay.value())

    @staticmethod
    def _copy_wallpaper_to_data(image_path: str) -> Path:
        """
        将壁纸复制到程序数据目录，避免依赖用户原文件的位置。

        :param image_path: 用户选择的源图片路径
        :return: 程序托管目录中的目标文件路径
        """
        source = Path(image_path).expanduser().resolve(strict=True)
        if not source.is_file():
            raise OSError(PersonalizationGroupText.ERR_WALLPAPER_NOT_FILE.format(source=source))

        target_dir = config.DATA_DIR / "themes"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"wallpaper_{uuid4().hex}{source.suffix.lower()}"
        if not PathFuc.utility.copy(source, target, smart=False):
            raise OSError(
                PersonalizationGroupText.ERR_WALLPAPER_COPY_FAILED.format(source=source, target=target)
            )
        return target

    @staticmethod
    def _remove_previous_managed_wallpaper(old_path: str, new_path: str) -> None:
        """
        只清理程序自己管理的旧壁纸，不删除用户选取的原文件。

        :param old_path: 替换前的壁纸路径
        :param new_path: 当前生效的壁纸路径
        """
        if not old_path:
            return

        old = Path(old_path).expanduser()
        managed_dir = (config.DATA_DIR / "themes").resolve()  # 划定安全删除边界，防止误删用户目录文件
        try:
            old_resolved = old.resolve(strict=True)
            if old_resolved == Path(new_path).resolve() or not old_resolved.is_relative_to(managed_dir):
                return  # 当前正在使用或不在托管目录内则跳过删除
            old_resolved.unlink(missing_ok=True)
        except OSError as error:
            logger.warning(
                PersonalizationGroupText.LOG_WALLPAPER_CLEANUP_FAILED.format(error=error)
            )  # 清理异常仅告警，不影响新壁纸生效

    def _on_wallpaper_overlay_changed(self, value: int) -> None:
        """
        保存图片遮罩比例并动态更新背景明暗。

        :param value: 白色遮罩强度百分比（0-70）
        """
        self.card_wallpaper_overlay.contentLabel.setText(
            PersonalizationGroupText.WALLPAPER_OVERLAY_FORMAT.format(value=value)
        )  # 实时刷新滑块说明文案
        config.update_setting("general_theme_image_overlay", value)
        if config.settings.general_theme == "Image":
            self.wallpaperChanged.emit(config.settings.general_theme_image, value)  # 仅在图片模式下触发背景重绘

    @staticmethod
    def _on_color_changed(color: QColor) -> None:
        """
        响应强调色取色完成事件，更新全局主题颜色并根据策略决定是否写入配置。

        :param color: 用户选择的主题强调色
        """
        setThemeColor(color)  # 更新 Fluent 全局强调色
        config.update_setting("general_theme_color", color.name())  # 保存颜色值，使用标准十六进制格式
