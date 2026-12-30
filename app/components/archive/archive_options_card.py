from typing import Literal

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    CheckBox, LineEdit, PasswordLineEdit, PrimaryPushButton, PushButton, StrongBodyLabel, qconfig,
)

from app.components.archive.archive_options_panels import CompressOptionsPanel, ExtractOptionsPanel
from app.components.archive.archive_options_style import apply_drawer_style, apply_section_style
from app.constants import ArchiveOptionsCardText
from app.workers import ArchiveCompressParams as CompressParams, ArchiveExtractParams as ExtractParams
from common import config


class ArchiveOptionsCard(QWidget):
    """
    归档高级配置卡片组件。

    统一管理归档处理的常规控制项、输出目录以及解压/压缩模式的高级参数。
    根据当前模式切换对应参数页面，并负责相关配置的持久化与参数组装。
    """

    ACTION_REQUESTED = Signal()  # 用户点击主操作按钮时发射，由外部页面负责实际的解压或压缩任务

    _MODE_CONFIG: dict[Literal["extract", "compress"], tuple[str, str, str]] = {
        "extract": (
            ArchiveOptionsCardText.BTN_ACTION_EXTRACT,
            ArchiveOptionsCardText.PWD_PLACEHOLDER_EXTRACT,
            "解压中...",
        ),
        "compress": (
            ArchiveOptionsCardText.BTN_ACTION_COMPRESS,
            ArchiveOptionsCardText.PWD_PLACEHOLDER_COMPRESS,
            "压缩中...",
        ),
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化归档配置卡片。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(parent=parent)

        self._current_mode: Literal["extract", "compress"] = "extract"  # 记录当前处理模式，用于切换文案与参数栈

        self._init_ui()
        self._load_cached_state()  # 状态恢复先于事件绑定，避免首次加载误触写盘
        self._init_events()

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        初始化控件整体垂直布局。
        """
        self._root_layout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(0, 0, 0, 0)
        self._root_layout.setSpacing(16)  # 基础行与下方更多选项区块拉开舒适的整体间距

        self._init_control_row()  # 顶部常规控制行
        self._init_more_panel()  # 底部更多选项抽屉

    def _init_control_row(self) -> None:
        """
        构建常规控制行。

        包含删除源目标、手动密码、更多选项开关以及主操作按钮。
        """
        control_row = QHBoxLayout()
        control_row.setSpacing(14)

        self.cb_delete_src = CheckBox(ArchiveOptionsCardText.CB_DELETE_SRC, self)  # 任务完成后清理源文件
        self.cb_delete_src.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

        self.line_manual_pwd = PasswordLineEdit(self)  # 单次任务手动密码输入框
        self.line_manual_pwd.setPlaceholderText(ArchiveOptionsCardText.PWD_PLACEHOLDER_EXTRACT)
        self.line_manual_pwd.setFixedWidth(160)

        self.cb_more_opts = CheckBox(ArchiveOptionsCardText.CB_MORE_OPTS, self)  # 高级选项抽屉折叠开关
        self.cb_more_opts.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

        self.btn_action = PrimaryPushButton(ArchiveOptionsCardText.BTN_ACTION_EXTRACT, self)  # 主操作按钮
        self.btn_action.setFixedWidth(120)

        control_row.addWidget(self.cb_delete_src)  # 注册部分元素
        control_row.addWidget(self.line_manual_pwd)
        control_row.addWidget(self.cb_more_opts)

        control_row.addStretch(1)  # 弹簧挤压使主操作按钮靠右对齐
        control_row.addWidget(self.btn_action)

        self._root_layout.addLayout(control_row)

    def _init_more_panel(self) -> None:
        """
        构建更多选项抽屉。

        包含输出目录选择行以及解压/压缩模式专属参数页面。
        """
        self.more_panel = QWidget(self)  # 将整个“更多选项”区域包装在一个统一的轻量卡片容器中
        self.more_panel.setObjectName("MoreOptionsDrawer")
        self.more_panel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        more_layout = QVBoxLayout(self.more_panel)
        more_layout.setContentsMargins(16, 14, 16, 16)
        more_layout.setSpacing(14)

        # -------------------- 导出目标目录 --------------------

        dst_section = QWidget(self.more_panel)
        dst_section.setObjectName("SectionContainer")
        dst_section.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._dst_section_ref = dst_section  # 缓存引用以便主题切换时同步刷新

        dst_layout = QVBoxLayout(dst_section)
        dst_layout.setContentsMargins(14, 8, 14, 10)
        dst_layout.setSpacing(4)

        dst_layout.addWidget(StrongBodyLabel("导出目录", dst_section))

        dst_row = QHBoxLayout()
        dst_row.setSpacing(8)
        dst_row.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self.line_dst = LineEdit(dst_section)  # 目标路径选择
        self.line_dst.setPlaceholderText(ArchiveOptionsCardText.DST_PLACEHOLDER)

        self.btn_select_dst = PushButton(ArchiveOptionsCardText.BTN_SELECT_DST, dst_section)
        self.btn_select_dst.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

        dst_row.addWidget(self.line_dst, 1)
        dst_row.addWidget(self.btn_select_dst)
        dst_layout.addLayout(dst_row)

        more_layout.addWidget(dst_section)

        # -------------------- 解压 / 压缩 模式参数栈 --------------------

        self.param_stack = QStackedWidget(self.more_panel)
        self.param_stack.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        self.extract_panel = ExtractOptionsPanel(self.param_stack)
        self.compress_panel = CompressOptionsPanel(self.param_stack)

        self.param_stack.addWidget(self.extract_panel)
        self.param_stack.addWidget(self.compress_panel)
        more_layout.addWidget(self.param_stack)

        self._root_layout.addWidget(self.more_panel)
        self.refresh_background_style()

    # ============================== 事件与配置持久化 ==============================

    def _init_events(self) -> None:
        """
        绑定内部控件交互信号与全局配置持久化更新。
        """
        # -------------------- 控制栏与全局操作 --------------------

        self.cb_more_opts.toggled.connect(self._on_more_options_toggled)  # 高级配置与输出抽屉的展开/折叠
        self.cb_delete_src.toggled.connect(
            lambda v: config.update_setting("archive_auto_clean", v)
        )  # 任务成功后是否自动清理源文件
        self.btn_select_dst.clicked.connect(self._on_choose_output_dir)  # 输出目标目录选择弹窗
        self.btn_action.clicked.connect(self.ACTION_REQUESTED.emit)  # 主操作按钮触发向外请求（解压或压缩）

        try:
            qconfig.themeChanged.connect(self.refresh_background_style)
        except AttributeError:
            pass

    def _load_cached_state(self) -> None:
        """
        根据持久化配置恢复历史设置。

        当配置不存在或配置值无效时，使用对应控件的默认值。
        """
        # -------------------- 控制行状态 --------------------

        self.cb_delete_src.setChecked(bool(getattr(config.settings, "archive_auto_clean", False)))
        expand_more = bool(getattr(config.settings, "archive_expand_more", False))
        self.cb_more_opts.setChecked(expand_more)
        self.more_panel.setVisible(expand_more)

    def _on_more_options_toggled(self, checked: bool) -> None:
        """
        展开或折叠更多选项抽屉。

        :param checked: 是否展开高级选项区域
        """
        self.more_panel.setVisible(checked)
        config.update_setting("archive_expand_more", checked)

    def _on_choose_output_dir(self) -> None:
        """
        弹出目录选择框并填入输出目录。
        """
        directory = QFileDialog.getExistingDirectory(self, ArchiveOptionsCardText.DIALOG_SELECT_DST_TITLE)
        if directory:
            self.line_dst.setText(directory)

    def _set_more_opts_checked_silent(self, checked: bool) -> None:
        """
        静默同步更多选项复选框与抽屉显隐状态，不触发配置写盘。
        """
        if self.cb_more_opts.isChecked() != checked:
            self.cb_more_opts.blockSignals(True)
            self.cb_more_opts.setChecked(checked)
            self.cb_more_opts.blockSignals(False)
        self.more_panel.setVisible(checked)

    # ============================== 对外公共接口 ==============================

    def switch_mode(self, route_key: Literal["extract", "compress"]) -> None:
        """
        切换当前归档处理模式。

        根据模式更新主操作按钮文字、密码输入框提示以及高级参数页面。

        :param route_key: 模式标识，支持 "extract" 和 "compress"
        """
        self._current_mode = route_key
        btn_text, pwd_placeholder, _ = self._MODE_CONFIG[route_key]

        self.btn_action.setText(btn_text)
        self.line_manual_pwd.setPlaceholderText(pwd_placeholder)
        panel = self.extract_panel if route_key == "extract" else self.compress_panel
        self.param_stack.setCurrentWidget(panel)

    def get_output_path(self) -> str:
        """
        获取清洗后的输出目录路径。

        :return: 去除首尾空白后的输出目录字符串
        """
        return self.line_dst.text().strip()

    def set_output_path(self, path: str) -> None:
        """
        设置输出目录路径。

        :param path: 待设置的输出目录路径
        """
        self.line_dst.setText(path)

    def set_action_busy(self, is_busy: bool, busy_text: str = "") -> None:
        """
        设置主操作按钮的任务执行状态。

        :param is_busy: 是否处于任务运行状态
        :param busy_text: 任务执行期间按钮显示的文字，留空则根据当前模式自适应
        """
        self.btn_action.setEnabled(not is_busy)  # 任务运行期间禁用按钮，防止重复提交
        default_text, _, default_busy_text = self._MODE_CONFIG[self._current_mode]

        if is_busy:
            self.btn_action.setText(busy_text or default_busy_text)
        else:  # 根据当前模式恢复对应的默认按钮文字
            self.btn_action.setText(default_text)

    def collapse_more_panel(self, silent: bool = True) -> None:
        """
        收起更多选项抽屉。

        :param silent: 是否静默收起：
                    - True 时屏蔽信号，仅收起界面而不触发配置持久化写盘，保留用户原有的默认展开偏好；
                    - False 时等同于用户手动反选
        """
        if not hasattr(self, "cb_more_opts") or not self.cb_more_opts.isChecked():
            return

        if silent:
            self._set_more_opts_checked_silent(False)
        else:
            self.cb_more_opts.setChecked(False)

    def refresh_background_style(self) -> None:
        """
        统一刷新抽屉、导出目录及子面板区块的主题与背景透明度。
        """
        apply_drawer_style(self.more_panel)
        if hasattr(self, "_dst_section_ref") and self._dst_section_ref:
            apply_section_style(self._dst_section_ref)

        # noinspection PyProtectedMember
        self.extract_panel._update_sections_theme()
        # noinspection PyProtectedMember
        self.compress_panel._update_sections_theme()

    def restore_more_panel(self) -> None:
        """
        根据持久化配置恢复更多选项抽屉的展开状态。
        """
        if not hasattr(self, "cb_more_opts"):
            return

        saved_expand = bool(getattr(config.settings, "archive_expand_more", False))
        self._set_more_opts_checked_silent(saved_expand)

    def get_extract_params(self, sources: list[str]) -> ExtractParams:
        """
        根据当前界面配置构造解压任务参数。

        :param sources: 已完成清洗的源文件或目录路径列表
        :return: 解压 Worker 所需的 ExtractParams 参数对象
        """
        extraction = self.extract_panel.combo_extraction.currentData() or "n"
        overwrite = self.extract_panel.combo_overwrite.currentData() or "r"
        engine = str(self.extract_panel.combo_extract_engine.currentData() or "collect_archives")

        is_collect = engine == "collect_archives"  # 只有当前使用标准归档收集引擎时，deep / force 两个参数才由对应控件决定
        deep = self.extract_panel.cb_deep.isChecked() if is_collect else True
        force = self.extract_panel.cb_force_extract.isChecked() if is_collect else False

        return ExtractParams(
            source_path=sources if len(sources) > 1 else (sources[0] if sources else ""),
            output_dir=self.get_output_path(),
            extraction=extraction,
            overwrite=overwrite,
            delete_source=self.cb_delete_src.isChecked(),
            auto_pwd=self.extract_panel.cb_auto_pwd.isChecked(),
            manual_pwd=self.line_manual_pwd.text().strip(),
            engine=engine,
            deep=deep,
            force=force,
        )

    def get_compress_params(self, sources: list[str]) -> CompressParams:
        """
        根据当前界面配置构造压缩任务参数。

        同时完成格式转换、分卷参数清洗以及排除扩展名标准化。

        :param sources: 已完成清洗的源文件或目录路径列表
        :return: 压缩任务所需的参数字典
        """
        params = self.compress_panel.get_compress_params(sources)
        return CompressParams(
            sources=sources,
            output_dir=self.get_output_path(),
            engine=params.engine,
            archive=params.archive,
            level=params.level,
            password=self.line_manual_pwd.text().strip(),
            root=params.root,
            delete=self.cb_delete_src.isChecked(),
            volume=params.volume,
            exclude=params.exclude,
            tag_folder=params.tag_folder,
            clean_before=params.clean_before,
            allow_types=params.allow_types,
            fast=params.fast,
            test=params.test,
            skip_files=params.skip_files,
        )
