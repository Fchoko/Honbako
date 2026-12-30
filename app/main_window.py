from pathlib import Path

from PySide6.QtCore import QEvent, QLibraryInfo, QLocale, Qt, QTranslator
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QWidget
from qfluentwidgets import (
    FluentIcon as FIF, FluentTranslator, FluentWindow, NavigationItemPosition,
    Theme, SettingCard, isDarkTheme, qconfig, setTheme, setThemeColor,
)

from app.components import LogWindow
from app.constants import MainWindowText, ThemeConstants
from app.views import ArchiveView, PasswordView, SettingsView
from common import config


class MainWindow(FluentWindow):
    """
    Honbako 应用程序主窗口。

    负责初始化主窗口、恢复主题与壁纸配置，并装配归档、密码管理与设置页面。
    """

    def __init__(self) -> None:
        """
        初始化主窗口及各功能页面。
        """
        super().__init__()

        self.log_window: LogWindow | None = None  # 全局统一的浮动日志窗口实例

        # -------------------- 1. 窗口与核心状态 --------------------

        self._init_window_state()

        # -------------------- 2. 主题、导航与壁纸图层 --------------------

        self._init_translator()  # 加载 Qt 系统组件中文翻译（解决取色器、文件对话框英文问题）
        self._init_theme()  # 恢复全局主题配置
        self._init_sub_interfaces()  # 装配子页面导航
        self._init_wallpaper_layers()  # 建立样式快照与壁纸底层图层
        self._init_wallpaper_bindings()  # 绑定壁纸变更信号并应用初始壁纸

    # ============================== 初始化与生命周期 ==============================

    def _init_window_state(self) -> None:
        """
        配置主窗口基础属性与壁纸/日志相关状态字段。
        """
        self.setWindowTitle(MainWindowText.WINDOW_TITLE)
        self.resize(1000, 720)
        self.setMinimumSize(831, 572)  # 固定初始可用最小尺寸，避免子页面显示任务卡片时动态撑高窗口

        self.log_window: LogWindow | None = None  # 全局统一的浮动日志窗口实例
        self.log_nav_item = None  # 底部执行日志导航项引用

        self._wallpaper_source = QPixmap()
        self._wallpaper_overlay: int = 30
        self._wallpaper_surface_style: str = "light"
        self._wallpaper_targets: list[QWidget] = []
        self._wallpaper_layers: dict[QWidget, QLabel] = {}

    def _init_wallpaper_layers(self) -> None:
        """
        快照各页面控件基准样式，并为目标容器创建底层壁纸图层。
        """
        # -------------------- 1. 记录基准样式快照 --------------------

        self._password_table_base_style = self.password_view.table.styleSheet()
        self._setting_card_base_styles = {
            card: card.styleSheet() for card in self.settings_view.findChildren(SettingCard)
        }

        # -------------------- 2. 挂载事件过滤与壁纸图层 --------------------

        self.stackedWidget.installEventFilter(self)
        self._wallpaper_targets = [self.archive_view, self.password_view, self.settings_view.viewport()]
        for target in self._wallpaper_targets:
            target.installEventFilter(self)
            layer = QLabel(target)
            layer.setObjectName("wallpaperLayer")
            layer.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            layer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            layer.lower()  # 背景图始终位于页面内容下方，不拦截交互
            layer.hide()
            self._wallpaper_layers[target] = layer

    def _init_wallpaper_bindings(self) -> None:
        """
        绑定个性化壁纸信号，并按当前配置应用首屏壁纸。
        """
        self.settings_view.group_personalization.wallpaperChanged.connect(self._apply_wallpaper)
        initial_image = (
            getattr(config.settings, "general_theme_image", "")
            if config.settings.general_theme == "Image"
            else ""
        )
        initial_overlay = int(getattr(config.settings, "general_theme_image_overlay", 30))
        self._apply_wallpaper(initial_image, initial_overlay)

    def eventFilter(self, watched, event) -> bool:
        """
        窗口内容尺寸变化时，重新按比例裁切背景图片。

        :param watched: 被监听的 Qt 对象
        :param event: 捕获到的事件对象
        :return: 是否拦截该事件
        """
        stacked_widget = getattr(self, "stackedWidget", None)  # Qt 在父类初始化期间也可能调用该覆写方法
        targets = getattr(self, "_wallpaper_targets", ())
        if event.type() == QEvent.Type.Resize and (watched is stacked_widget or watched in targets):
            self._refresh_wallpaper()
        return super().eventFilter(watched, event)

    # ============================== 壁纸与主题外观 ==============================

    def _apply_wallpaper(self, image_path: str, overlay: int = 30) -> None:
        """
        加载图片主题，并为卡片启用半透明衬底；无有效图片时回退至浅色/深色主题。

        :param image_path: 壁纸文件路径，为空时关闭图片主题
        :param overlay: 白色柔化遮罩透明度百分比（0~70）
        """
        # -------------------- 1. 无壁纸回退至常规主题 --------------------

        if not image_path or not Path(image_path).is_file():
            self._wallpaper_source = QPixmap()
            dark_theme = isDarkTheme()
            self._set_wallpaper_surface_style("dark" if dark_theme else "light")
            self.stackedWidget.setProperty("isTransparent", False)
            for target in self._wallpaper_targets:
                target.setAutoFillBackground(False)
                target.setPalette(QApplication.palette())
                self._wallpaper_layers[target].hide()
            self.settings_view.viewport().setStyleSheet("background: transparent;")
            self.setStyleSheet(self._dark_theme_stylesheet() if dark_theme else "")
            self._apply_archive_card_surface(image=False, dark=dark_theme)
            self._apply_setting_card_theme(dark_theme)
            self.stackedWidget.style().unpolish(self.stackedWidget)
            self.stackedWidget.style().polish(self.stackedWidget)
            self.archive_view.options_card.refresh_background_style()
            return

        # -------------------- 2. 校验并载入壁纸 --------------------

        pixmap = QPixmap(image_path)
        if pixmap.isNull():
            return

        self._wallpaper_source = pixmap
        self._wallpaper_overlay = max(0, min(int(overlay), 70))
        self._set_wallpaper_surface_style("image")
        self._apply_archive_card_surface(image=True, dark=False)
        self._apply_setting_card_theme(False)

        # -------------------- 3. 穿透外层容器并激活壁纸图层 --------------------

        self.stackedWidget.setProperty("isTransparent", True)  # QFluentWidgets 的外层 StackedWidget 默认带半透明白底，切换为透明样式
        self.stackedWidget.style().unpolish(self.stackedWidget)
        self.stackedWidget.style().polish(self.stackedWidget)

        for target in self._wallpaper_targets:  # 背景图层作为页面的底层子控件，避免被 FluentWindow 页面自身的绘制覆盖
            target.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
            target.setAutoFillBackground(False)
            self._wallpaper_layers[target].show()
            self._wallpaper_layers[target].lower()
        for child in self.stackedWidget.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
            child.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            child.setAutoFillBackground(False)
        for page in (self.archive_view, self.password_view, self.settings_view):
            page.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            page.setAutoFillBackground(False)
            if hasattr(page, "viewport"):
                page.viewport().setStyleSheet("background: transparent;")

        # -------------------- 4. 卡片半透明衬底与刷新裁切 --------------------

        self.setStyleSheet("""
            CardWidget, SettingCard, SettingCardGroup {
                background-color: rgba(255, 255, 255, 230);
                border: 1px solid rgba(255, 255, 255, 150);
                border-radius: 8px;
            }
        """)  # 只给承载内容的卡片加浅色半透明衬底，避免文字直接压在壁纸上
        self.archive_view.options_card.refresh_background_style()
        self._refresh_wallpaper()

    def _set_wallpaper_surface_style(self, theme: str) -> None:
        """
        按当前主题切换密码表格的底色，图片主题下保留柔化遮罩。

        :param theme: 目标表面风格（"image"、"dark" 或 "light"）
        """
        if self._wallpaper_surface_style == theme:
            return

        if theme == "image":
            self.password_view.table.setStyleSheet(
                f"{self._password_table_base_style}\n"
                "QTableView { background: rgba(255, 255, 255, 200); }"
            )
        elif theme == "dark":
            self.password_view.table.setStyleSheet(
                f"{self._password_table_base_style}\n"
                "QTableView { background: rgb(37, 37, 37); color: rgb(245, 245, 245); }\n"
                "QHeaderView::section { background: rgb(48, 48, 48); color: rgb(235, 235, 235); }"
            )
        else:
            self.password_view.table.setStyleSheet(self._password_table_base_style)

        self._wallpaper_surface_style = theme

    def _apply_setting_card_theme(self, dark: bool) -> None:
        """
        修正设置卡片内固定的浅色文字样式，使深色模式下文字与卡片底色匹配。

        :param dark: 是否处于深色主题
        """
        for card, base_style in self._setting_card_base_styles.items():
            if dark:
                card.setStyleSheet(
                    f"{base_style}\n"
                    "QLabel { color: rgb(240, 240, 240); background: transparent; }\n"
                    "QLabel#contentLabel { color: rgb(190, 190, 190); }\n"
                    "QPushButton { color: rgb(240, 240, 240); background: rgb(55, 55, 58); "
                    "border: 1px solid rgb(80, 80, 84); }"
                )
            else:
                card.setStyleSheet(base_style)

    def _apply_archive_card_surface(self, image: bool, dark: bool) -> None:
        """
        为归档工作区主卡片显式设置图片、深色或浅色底色。

        :param image: 是否处于图片壁纸模式
        :param dark: 是否处于深色主题
        """
        if image:
            color = QColor(255, 255, 255, 115)
        elif dark:
            color = QColor(45, 45, 48)
        else:
            self.archive_view.work_card.setStyleSheet("")
            color = QColor(255, 255, 255, 170)

        self.archive_view.work_card.setBackgroundColor(color)
        self.archive_view.work_card.setStyleSheet("")
        self.archive_view.work_card.update()

    @staticmethod
    def _dark_theme_stylesheet() -> str:
        """
        为页面工作区和主要卡片补齐 Fluent 暗色主题未覆盖的背景色。

        :return: 暗色主题补充 QSS 字符串
        """
        return """
            FluentWindow, StackedWidget[isTransparent=false] {
                background-color: rgb(32, 32, 32);
                color: rgb(240, 240, 240);
            }
            QWidget#ArchiveView, QFrame#PasswordView, QScrollArea#SettingsView,
            QWidget#settingsContainer {
                background-color: rgb(32, 32, 32);
                color: rgb(240, 240, 240);
            }
            CardWidget, SettingCard, SettingCardGroup {
                background-color: rgb(45, 45, 48);
                color: rgb(240, 240, 240);
                border: 1px solid rgb(66, 66, 70);
                border-radius: 8px;
            }
            CardWidget#ArchiveWorkCard {
                background-color: rgb(45, 45, 48);
                border-color: rgb(66, 66, 70);
            }
            NavigationInterface {
                background-color: rgb(37, 37, 37);
            }
        """

    def _refresh_wallpaper(self) -> None:
        """
        等比放大并居中裁切图片，填满内容区域且不拉伸变形。
        """
        if self._wallpaper_source.isNull():
            return

        for target, layer in self._wallpaper_layers.items():
            target_size = target.size()
            if target_size.width() <= 0 or target_size.height() <= 0:
                continue

            scaled = self._wallpaper_source.scaled(
                target_size,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            left = max(0, (scaled.width() - target_size.width()) // 2)
            top = max(0, (scaled.height() - target_size.height()) // 2)
            background = scaled.copy(left, top, target_size.width(), target_size.height())

            if self._wallpaper_overlay:
                painter = QPainter(background)
                painter.setOpacity(self._wallpaper_overlay / 100)
                painter.fillRect(background.rect(), QColor("white"))
                painter.end()

            layer.setGeometry(target.rect())
            layer.setPixmap(background)
            layer.lower()
            layer.update()

    # ============================== 翻译、主题与导航 ==============================

    @staticmethod
    def _init_translator() -> None:
        """
        自动向全局 QApplication 实例安装 Qt 及 QFluentWidgets 的自带中文翻译器。

        确保 ColorPickerButton 取色弹窗、文件选择框等原生或第三方组件的按钮和标签正确显示为中文。
        """
        app_instance = QApplication.instance()
        if not app_instance:
            return

        # -------------------- 1. Qt 原生控件中文翻译 --------------------

        qt_translator = QTranslator(app_instance)
        if qt_translator.load("qt_zh_CN", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app_instance.installTranslator(qt_translator)

        # -------------------- 2. QFluentWidgets 中文翻译 --------------------

        fluent_translator = FluentTranslator(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
        app_instance.installTranslator(fluent_translator)

        app_instance._qt_translator = qt_translator  # 绑定翻译器生命周期至 QApplication 实例，防止被 Python 垃圾回收导致翻译失效
        app_instance._fluent_translator = fluent_translator

    @staticmethod
    def _init_theme() -> None:
        """
        从全局配置中恢复 Fluent 基础主题模式与强调色。

        主题模式和强调色均优先读取 AppSettings 中的持久化配置，当配置不存在或配置值无效时使用默认值。
        """
        # -------------------- 1. 恢复主题模式 --------------------

        saved_theme: str = getattr(config.settings, "general_theme", "Auto")
        theme_enum = (
            Theme.LIGHT
            if saved_theme == "Image"
            else ThemeConstants.CONFIG_TO_THEME.get(saved_theme, Theme.AUTO)
        )

        qconfig.set(qconfig.themeMode, theme_enum)  # 同步 qconfig 与当前 Fluent 全局主题
        setTheme(theme_enum)

        # -------------------- 2. 恢复自定义强调色 --------------------

        saved_color: str = getattr(config.settings, "general_theme_color", "#0078D4")
        qcolor = QColor(saved_color)

        if qcolor.isValid():  # 仅在配置颜色有效时更新全局强调色
            qconfig.set(qconfig.themeColor, qcolor)
            setThemeColor(qcolor)

    def _init_sub_interfaces(self) -> None:
        """
        初始化主窗口的子页面及导航项。

        按照功能区域将页面注册到 FluentWindow 导航栏，其中主要功能位于顶部，设置中心固定在底部。
        """
        # -------------------- 1. 归档主工作台 --------------------

        self.archive_view = ArchiveView(self)
        self.addSubInterface(
            self.archive_view,
            FIF.ZIP_FOLDER,
            MainWindowText.NAV_ARCHIVE,
            position=NavigationItemPosition.TOP,
        )

        # -------------------- 2. 密码本管理 --------------------

        self.password_view = PasswordView(self)
        self.addSubInterface(
            self.password_view,
            FIF.LABEL,  # 可选用 FIF.LABEL 或 FIF.PASSWORD
            MainWindowText.NAV_PASSWORD,
            position=NavigationItemPosition.TOP,
        )

        # -------------------- 3. 全局日志控制按钮--------------------

        self.log_nav_item = self.navigationInterface.addItem(
            routeKey="global_log",
            icon=FIF.APPLICATION,
            text=MainWindowText.NAV_LOG,
            onClick=self._toggle_global_log_window,
            position=NavigationItemPosition.BOTTOM,
        )
        if self.log_nav_item:
            self.log_nav_item.setToolTip(MainWindowText.TOOLTIP_SHOW_LOG)

        # -------------------- 4. 全局设置 --------------------

        self.settings_view = SettingsView(self)
        self.addSubInterface(
            self.settings_view,
            FIF.SETTING,
            MainWindowText.NAV_SETTINGS,
            position=NavigationItemPosition.BOTTOM,
        )

    def _toggle_global_log_window(self, _checked: bool = False) -> None:
        """
        全局控制浮动日志窗口的显示、隐藏、吸附与悬停提示动态更新。

        :param _checked: 导航项点击时传递的选中状态布尔值（当前未参与状态切换）
        """
        # -------------------- 1. 懒加载并切换日志窗口 --------------------

        if self.log_window is None:
            self.log_window = LogWindow(self)

        is_visible = self.log_window.toggle(self)

        # -------------------- 2. 同步导航项悬停提示 --------------------

        if self.log_nav_item:
            tooltip = MainWindowText.TOOLTIP_HIDE_LOG if is_visible else MainWindowText.TOOLTIP_SHOW_LOG
            self.log_nav_item.setToolTip(tooltip)

    def closeEvent(self, event) -> None:
        """
        主窗口关闭时，强力关闭并清理全局日志窗口，防止僵尸窗口残留。
        """
        if self.log_window is not None:
            try:
                self.log_window.close()
                self.log_window.deleteLater()
                self.log_window = None  # noinspection PyAttributeOutsideInit
            except RuntimeError:
                pass
        super().closeEvent(event)
