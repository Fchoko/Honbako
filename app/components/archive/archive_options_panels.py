from typing import Literal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    BodyLabel, CheckBox, ComboBox, CompactSpinBox, LineEdit, StrongBodyLabel, qconfig,
)

from app.components.archive.archive_options_style import apply_section_style
from app.constants import ArchiveOptionsCardText
from app.workers import ArchiveCompressParams as CompressParams
from common import config


class _BaseOptionsPanel(QWidget):
    """
    高级配置参数面板的内部基类。

    统一管理 Design Tokens（视觉设计规范常量）、微型卡片容器、引擎联动栈，以及表单控件的声明式工厂方法。
    """

    # ============================== 视觉设计规范常量 ==============================

    PAGE_SPACING: int = 12  # 独立卡片与卡片之间的垂直间距
    SECTION_SPACING: int = 16  # 同一行内部各个控件之间的标准水平间距
    PANEL_SPACING: int = 12  # 引擎专属联动参数内部的水平间距

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化高级配置参数面板基类。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(parent=parent)

        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)  # 设宽度随父级偏好，高度根据内部动态内容自适应收缩/撑开

        self._root_layout = QVBoxLayout(self)  # 初始化根垂直布局，统一管理内部区块卡片的垂直流式排列
        self._root_layout.setContentsMargins(0, 0, 0, 0)
        self._root_layout.setSpacing(self.PAGE_SPACING)

        self._sections: list[QWidget] = []  # 缓存所有区块容器，用于主题切换时实时刷新样式

        try:
            qconfig.themeChanged.connect(self._update_sections_theme)  # 监听全局主题切换信号
        except AttributeError:
            pass

    def _create_section(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        """
        快速创建一个带微型卡片样式和标题的独立区块容器。

        :param title: 区块大标题文本
        :return: (区块容器控件, 区块内部的垂直布局对象)
        """
        container = QWidget(self)
        container.setObjectName("SectionContainer")
        container.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        self._sections.append(container)
        apply_section_style(container)  # 应用当前主题样式

        layout = QVBoxLayout(container)
        layout.setContentsMargins(14, 8, 14, 10)  # 收紧上下内边距
        layout.setSpacing(4)  # 严格锁死主标题与下方内容行的紧凑间距

        layout.addWidget(StrongBodyLabel(title, container))
        self._root_layout.addWidget(container)
        return container, layout

    @staticmethod
    def _create_row(layout: QVBoxLayout, spacing: int = SECTION_SPACING) -> QHBoxLayout:
        """
        在指定区块中创建一个标准左对齐的水平行布局。

        :param layout: 父级垂直布局容器
        :param spacing: 水平行内部控件间距
        :return: 创建完成的 QHBoxLayout 对象
        """
        row = QHBoxLayout()
        row.setSpacing(spacing)
        row.setAlignment(Qt.AlignmentFlag.AlignLeft)

        layout.addLayout(row)
        return row

    def _bind_checkbox(
            self,
            text: str,
            config_key: str,
            default: bool = False,
            tooltip: str = "",
            parent: QWidget | None = None,
    ) -> CheckBox:
        """
        声明式创建并自动绑定配置的复选框。

        自动完成实例创建、尺寸策略设置、提示文本绑定、缓存状态加载及配置持久化事件监听。

        :param text: 勾选框显示文本
        :param config_key: 对应全局配置文件的键名
        :param default: 默认布尔值
        :param tooltip: 鼠标悬停提示说明
        :param parent: 可选的自定义父级控件
        :return: 配置完成的 CheckBox 实例
        """
        cb = CheckBox(text, parent or self)
        cb.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        if tooltip:
            cb.setToolTip(tooltip)

        cb.setChecked(bool(getattr(config.settings, config_key, default)))  # 从持久化配置中加载历史缓存状态
        cb.toggled.connect(lambda v: config.update_setting(config_key, v))  # 绑定状态切换信号，触发配置写盘更新
        return cb

    def _bind_combobox(
            self,
            items: list[tuple[str, str]],
            config_key: str,
            default: str,
            width: int = 180,
            parent: QWidget | None = None,
    ) -> ComboBox:
        """
        声明式创建并自动绑定配置的下拉菜单。

        自动完成菜单项装配、宽度设置、缓存状态索引恢复及联动配置写盘。

        :param items: 下拉选项列表，格式为 [(显示文本, UserData值), ...]
        :param config_key: 对应全局配置文件的键名
        :param default: 默认选项的 UserData 值
        :param width: 控件固定宽度
        :param parent: 可选的自定义父级控件
        :return: 配置完成的 ComboBox 实例
        """
        combo = ComboBox(parent or self)
        combo.setFixedWidth(width)
        for label, data in items:
            combo.addItem(label, userData=data)

        saved = getattr(config.settings, config_key, default)  # 根据缓存的 UserData 恢复历史选中项
        idx = combo.findData(saved)
        if idx >= 0:
            combo.setCurrentIndex(idx)

        combo.currentIndexChanged.connect(
            lambda: config.update_setting(config_key, combo.currentData())
        )  # 绑定选项切换信号，触发配置写盘更新
        return combo

    def _create_dynamic_engine_stack(
            self,
            parent_row: QHBoxLayout,
            panels: list[QWidget],
            spacing: int = PANEL_SPACING,
    ) -> QStackedWidget:
        """
        高度复用的通用多面板栈工厂方法。

        :param parent_row: 引擎行水平布局
        :param panels: 面板控件列表
        :param spacing: 专属面板内部水平控件间距
        :return: 配置完成的 QStackedWidget 实例
        """
        stack = QStackedWidget(self)
        stack.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

        for panel in panels:
            layout = panel.layout()
            if layout is not None:
                layout.setContentsMargins(0, 0, 0, 0)  # 贴合引擎行基线，避免栈内额外留白
                layout.setSpacing(spacing)
            stack.addWidget(panel)

        parent_row.addWidget(stack)
        parent_row.addStretch(1)  # 吸收剩余水平空间，保持联动面板靠左紧凑
        return stack

    def _update_sections_theme(self) -> None:
        """
        响应全局主题变更信号，批量刷新所有已创建区块容器的主题样式。
        """
        for container in self._sections:
            if container:
                apply_section_style(container)


class CompressOptionsPanel(_BaseOptionsPanel):
    """
    压缩模式专属的高级参数子页面。

    包含压缩格式、压缩等级、根目录保留、分卷大小以及排除项等配置。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化压缩参数面板。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(parent=parent)

        self._init_ui()
        self._load_cached_state()
        self._init_events()
        self._update_compress_engine_panel()

    def _init_ui(self) -> None:
        """
        初始化压缩面板的整体垂直布局及内部表单控件。
        """
        # ----------------- 1. 通用选项层 -----------------

        _, general_layout = self._create_section(ArchiveOptionsCardText.TITLE_SECTION_GENERAL)

        row1 = self._create_row(general_layout, spacing=14)  # 行 1：核心参数
        row1.addWidget(BodyLabel(ArchiveOptionsCardText.LBL_ARCHIVE_FMT, self))  # 压缩格式
        self.combo_archive_fmt = ComboBox(self)
        self.combo_archive_fmt.setFixedWidth(80)
        self.combo_archive_fmt.addItems(["7z", "zip", "tar"])
        row1.addWidget(self.combo_archive_fmt)

        row1.addWidget(BodyLabel(ArchiveOptionsCardText.LBL_LEVEL, self))  # 压缩等级
        self.spin_level = CompactSpinBox(self)
        self.spin_level.setRange(0, 9)
        self.spin_level.setSingleStep(1)
        self.spin_level.setFixedWidth(80)
        row1.addWidget(self.spin_level)

        self.cb_root = self._bind_checkbox(
            ArchiveOptionsCardText.CB_ROOT, "archive_compress_include_root", False
        )  # 保留根目录
        row1.addWidget(self.cb_root)

        self.cb_test = self._bind_checkbox(
            ArchiveOptionsCardText.CB_TEST,
            "archive_compress_test",
            True,
            tooltip=ArchiveOptionsCardText.TIP_TEST
        )  # 压缩后完整性测试
        row1.addWidget(self.cb_test)

        self.cb_clean_before = self._bind_checkbox(
            ArchiveOptionsCardText.CB_CLEAN_NONMEDIA,
            "archive_compress_clean_nonmedia",
            False,
            tooltip=ArchiveOptionsCardText.TIP_CLEAN_NONMEDIA
        )  # 清除非媒体
        row1.addWidget(self.cb_clean_before)

        self.cb_tag_folder = self._bind_checkbox(
            ArchiveOptionsCardText.CB_TAG_MEDIA,
            "archive_compress_tag_media",
            False,
            tooltip=ArchiveOptionsCardText.TIP_TAG_MEDIA
        )  # 媒体标记
        row1.addWidget(self.cb_tag_folder)

        row1.addStretch(1)

        row2 = self._create_row(general_layout, spacing=12)  # 行 2：输入框组
        self.line_volume = LineEdit(self)
        self.line_volume.setPlaceholderText(ArchiveOptionsCardText.VOLUME_PLACEHOLDER)  # 分卷大小，例如 100M、1G
        row2.addWidget(self.line_volume, 2)

        self.line_exclude = LineEdit(self)
        self.line_exclude.setPlaceholderText(ArchiveOptionsCardText.EXCLUDE_PLACEHOLDER)  # 排除项支持多个扩展名
        row2.addWidget(self.line_exclude, 3)

        # ----------------- 2. 检索引擎与策略 -----------------

        _, engine_layout = self._create_section(ArchiveOptionsCardText.TITLE_SECTION_ENGINE)
        engine_row = self._create_row(engine_layout)

        engine_row.addWidget(BodyLabel(ArchiveOptionsCardText.LBL_ENGINE, self))  # 压缩检索引擎标签
        self.combo_compress_engine = self._bind_combobox([
            (ArchiveOptionsCardText.ENGINE_COMPRESS_DIRECT, "direct"),
            (ArchiveOptionsCardText.ENGINE_COMPRESS_CHILDREN, "children"),
            (ArchiveOptionsCardText.ENGINE_COMPRESS_LEAF, "leaf"),
        ], "archive_compress_engine", "children", width=190)
        self.combo_compress_engine.currentIndexChanged.connect(self._update_compress_engine_panel)
        engine_row.addWidget(self.combo_compress_engine)

        self._panel_children_params = QWidget(self)  # 1. 子项模式专属面板 (children) - 包含“跳过文件”勾选框
        children_layout = QHBoxLayout(self._panel_children_params)
        self.cb_skip_files = self._bind_checkbox(
            ArchiveOptionsCardText.CB_SKIP_FILES,
            "archive_compress_skip_files",
            False,
            tooltip=ArchiveOptionsCardText.TIP_SKIP_FILES,
            parent=self._panel_children_params
        )
        children_layout.addWidget(self.cb_skip_files)
        children_layout.addStretch(1)

        self._panel_leaf_params = QWidget(self)  # 2. 叶子目录模式专属面板 (leaf) - 包含目标过滤与快速判定
        leaf_layout = QHBoxLayout(self._panel_leaf_params)
        leaf_layout.addWidget(BodyLabel(ArchiveOptionsCardText.LBL_LEAF_ALLOW, self._panel_leaf_params))
        self.combo_leaf_allow = self._bind_combobox([
            (ArchiveOptionsCardText.LEAF_ALLOW_MEDIA, "media"),
            (ArchiveOptionsCardText.LEAF_ALLOW_IMAGE, "image"),
            (ArchiveOptionsCardText.LEAF_ALLOW_VIDEO, "video"),
            (ArchiveOptionsCardText.LEAF_ALLOW_NONE, "none"),
        ], "archive_compress_leaf_allow", "media", width=160, parent=self._panel_leaf_params)
        leaf_layout.addWidget(self.combo_leaf_allow)

        self.cb_fast = self._bind_checkbox(
            ArchiveOptionsCardText.CB_FAST, "archive_compress_fast", False, parent=self._panel_leaf_params
        )  # 快速判定开关
        leaf_layout.addWidget(self.cb_fast)
        leaf_layout.addStretch(1)

        self._compress_engine_stack = self._create_dynamic_engine_stack(
            engine_row,
            [self._panel_children_params, self._panel_leaf_params],
            spacing=12,
        )  # 使用通用动态栈工厂组合多引擎面板栈（索引 0: children, 索引 1: leaf）

    def _init_events(self) -> None:
        """
        绑定非工厂方法类别的输入框失焦及其他特殊信号事件。
        """
        self.combo_archive_fmt.currentTextChanged.connect(
            lambda v: config.update_setting("archive_compress_format", v)
        )  # 输出归档格式（"7z", "zip", "tar"）
        self.spin_level.valueChanged.connect(
            lambda v: config.update_setting("archive_compress_level", int(v))
        )  # 压缩等级（0 ~ 9）
        self.line_volume.editingFinished.connect(
            lambda: config.update_setting("archive_compress_volume", self.line_volume.text().strip())
        )  # 分卷大小设置（失焦时持久化，去除首尾空白）
        self.line_exclude.editingFinished.connect(
            lambda: config.update_setting("archive_compress_exclude", self.line_exclude.text().strip())
        )  # 排除扩展名配置（失焦时持久化，去除首尾空白）

    def _load_cached_state(self) -> None:
        """
        加载格式、等级及输入框等非标准工厂控件的缓存状态。
        """
        saved_fmt = getattr(config.settings, "archive_compress_format", "7z")
        idx_fmt = self.combo_archive_fmt.findText(saved_fmt)
        if idx_fmt != -1:
            self.combo_archive_fmt.setCurrentIndex(idx_fmt)

        saved_level = int(getattr(config.settings, "archive_compress_level", 9))
        self.spin_level.setValue(max(0, min(9, saved_level)))

        self.line_volume.setText(str(getattr(config.settings, "archive_compress_volume", "")))
        self.line_exclude.setText(str(getattr(config.settings, "archive_compress_exclude", "")))

    def _update_compress_engine_panel(self) -> None:
        """
        根据当前压缩检索引擎刷新专属参数面板。

        叶子目录模式需要额外的文件类型过滤与快速检测参数，因此仅在 "leaf" 模式下显示对应参数面板。同时立即持久化当前引擎选择。
        """
        engine_key = self.combo_compress_engine.currentData()
        if engine_key == "children":
            self._compress_engine_stack.setVisible(True)
            self._compress_engine_stack.setCurrentWidget(self._panel_children_params)
        elif engine_key == "leaf":
            self._compress_engine_stack.setVisible(True)
            self._compress_engine_stack.setCurrentWidget(self._panel_leaf_params)
        else:
            self._compress_engine_stack.setVisible(False)

    def get_compress_params(self, sources: list[str]) -> CompressParams:
        """
        根据当前界面配置构造压缩任务参数。

        同时完成格式转换、分卷参数清洗以及排除扩展名标准化。

        :param sources: 已完成清洗的源文件或目录路径列表
        :return: 压缩任务所需的参数字典
        """
        fmt_text = self.combo_archive_fmt.currentText()
        archive_fmt: Literal["7z", "zip", "tar"] = fmt_text if fmt_text in ("7z", "zip", "tar") else "7z"

        level = int(self.spin_level.value())
        volume = self.line_volume.text().strip().upper()

        raw_exclude = self.line_exclude.text().strip()  # 兼容中文逗号，并统一去除扩展名前的 "."
        exclude = [
            ext.strip().lstrip(".").lower()
            for ext in raw_exclude.replace("，", ",").split(",")
            if ext.strip()
        ]

        engine: Literal["direct", "children", "leaf"] = self.combo_compress_engine.currentData() or "children"
        leaf_allow = self.combo_leaf_allow.currentData()
        allow_types = None if leaf_allow == "none" else leaf_allow

        return CompressParams(
            sources=sources,
            output_dir="",
            engine=engine,
            archive=archive_fmt,
            level=level,
            password="",
            root=self.cb_root.isChecked(),
            delete=False,
            volume=volume,
            exclude=exclude,
            tag_folder=self.cb_tag_folder.isChecked(),
            clean_before=self.cb_clean_before.isChecked(),
            allow_types=allow_types,
            fast=self.cb_fast.isChecked(),
            test=self.cb_test.isChecked(),
            skip_files=self.cb_skip_files.isChecked(),
        )


class ExtractOptionsPanel(_BaseOptionsPanel):
    """
    解压模式专属的高级参数子页面。

    包含密码匹配、解压目录模式、覆盖策略以及归档检索引擎等配置。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化解压参数面板。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(parent=parent)

        self._init_ui()
        self._load_cached_state()
        self._init_events()
        self._update_extract_engine_panel()

    def _init_ui(self) -> None:
        """
        初始化解压面板的整体垂直布局及内部表单控件。
        """
        # ----------------- 1. 通用选项层 -----------------

        _, general_layout = self._create_section(ArchiveOptionsCardText.TITLE_SECTION_GENERAL)
        general_row = self._create_row(general_layout)

        self.cb_auto_pwd = self._bind_checkbox(
            ArchiveOptionsCardText.CB_AUTO_PWD, "archive_extract_auto_pwd", True
        )  # 是否启用密码本自动匹配
        general_row.addWidget(self.cb_auto_pwd)

        general_row.addWidget(BodyLabel(ArchiveOptionsCardText.LBL_EXTRACTION, self))  # 解压目录生成策略
        self.combo_extraction = self._bind_combobox([
            (ArchiveOptionsCardText.EXTRACTION_NAME_FOLDER, "n"),
            (ArchiveOptionsCardText.EXTRACTION_AUTO, "a"),
        ], "archive_extract_mode", "n", width=220)
        general_row.addWidget(self.combo_extraction)

        general_row.addWidget(BodyLabel(ArchiveOptionsCardText.LBL_OVERWRITE, self))  # 文件冲突时的处理策略
        self.combo_overwrite = self._bind_combobox([
            (ArchiveOptionsCardText.OVERWRITE_RENAME, "r"),
            (ArchiveOptionsCardText.OVERWRITE_OVERWRITE, "o"),
            (ArchiveOptionsCardText.OVERWRITE_SKIP, "s"),
        ], "archive_extract_overwrite", "r", width=160)
        general_row.addWidget(self.combo_overwrite)

        general_row.addStretch(1)

        # ----------------- 2. 检索引擎层 -----------------

        _, engine_layout = self._create_section(ArchiveOptionsCardText.TITLE_SECTION_ENGINE)
        engine_row = self._create_row(engine_layout)

        engine_row.addWidget(BodyLabel(ArchiveOptionsCardText.LBL_ENGINE, self))  # 检索引擎选择
        self.combo_extract_engine = self._bind_combobox([
            (ArchiveOptionsCardText.ENGINE_COLLECT_ARCHIVES, "collect_archives"),
        ], "archive_extract_engine", "collect_archives", width=180)
        engine_row.addWidget(self.combo_extract_engine)

        self._panel_collect_archives = QWidget(self)  # 构建解压专属单面板容器
        collect_layout = QHBoxLayout(self._panel_collect_archives)

        self.cb_deep = self._bind_checkbox(
            ArchiveOptionsCardText.CB_DEEP, "archive_extract_deep", True, parent=self._panel_collect_archives
        )  # 是否递归扫描子目录
        collect_layout.addWidget(self.cb_deep)

        self.cb_force_extract = self._bind_checkbox(
            ArchiveOptionsCardText.CB_FORCE, "archive_extract_force", False, parent=self._panel_collect_archives
        )  # 是否强制执行解压操作
        collect_layout.addWidget(self.cb_force_extract)
        collect_layout.addStretch(1)

        self._engine_param_stack = self._create_dynamic_engine_stack(
            engine_row,
            [self._panel_collect_archives],
            spacing=self.PANEL_SPACING,
        )  # 使用通用动态栈工厂创建解压栈

    def _load_cached_state(self) -> None:
        """
        同步解压面板中需受引擎状态约束的控件初态（其余项已由 _bind_* 完成恢复）。
        """
        is_collect = (self.combo_extract_engine.currentData() or "collect_archives") == "collect_archives"
        self.cb_deep.setEnabled(is_collect)
        self.cb_force_extract.setEnabled(is_collect)

    def _init_events(self) -> None:
        """
        绑定解压引擎切换及联动子控件状态事件。
        """
        self.combo_extract_engine.currentIndexChanged.connect(self._on_extract_engine_changed)

    def _on_extract_engine_changed(self) -> None:
        """
        响应解压引擎切换，同步联动子控件可用性并刷新参数栈。
        """
        self._load_cached_state()
        self._update_extract_engine_panel()

    def _update_extract_engine_panel(self) -> None:
        """
        根据当前解压检索引擎刷新专属参数面板。

        当前仅提供 "collect_archives" 引擎，因此其对应参数面板在当前选中该引擎时显示；该结构为后续扩展其他检索引擎保留接口。
        """
        engine_key = self.combo_extract_engine.currentData()
        self._engine_param_stack.setVisible(engine_key == "collect_archives")
