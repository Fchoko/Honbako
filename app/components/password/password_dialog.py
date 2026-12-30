from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLineEdit, QStackedWidget, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    CaptionLabel, FlowLayout, FluentIcon as FIF, InfoBar, InfoBarPosition, PillPushButton, PlainTextEdit,
    PrimaryPushButton, PushButton, SubtitleLabel, TransparentToolButton, isDarkTheme, qconfig,
)

from app.components.password.tag_input_box import TagInputBox
from app.constants import PasswordDialogText
from common import config


class PasswordDialog(QDialog):
    """
    密码录入与编辑模态弹窗。

    整合单条精准录入与多行文本批量导入两种模式，内嵌标签流式输入框与常用标签推荐。
    支持与主界面联动防窥密文状态，以及从全局设置拉取默认初始标签，并完美支持深浅色主题实时自适应。
    """

    def __init__(
            self,
            password: str = "",
            tags: list[str] | None = None,
            frequent_tags: dict[str, int] | None = None,
            created_at: str = "",
            updated_at: str = "",
            is_edit: bool = False,
            is_password_masked: bool = False,
            parent: QWidget | None = None,
    ) -> None:
        """
        初始化密码录入与编辑弹窗。

        :param password: 初始回显密码内容（编辑模式使用）
        :param tags: 初始回显标签列表（若为 None 且为新增模式，则读取全局设置）
        :param frequent_tags: 常用标签与统计频次字典映射
        :param created_at: 记录添加时间（编辑模式）
        :param updated_at: 最近使用时间（编辑模式）
        :param is_edit: 是否为修改既有密码的编辑模式
        :param is_password_masked: 是否遵循主界面开启密文防窥遮罩
        :param parent: 父级 Qt 控件指针
        """
        super().__init__(parent=parent)

        self.setObjectName("PasswordDialog")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._freq_title_label: CaptionLabel | None = None  # 常用标签区标题标签引用（用于主题动态刷色）

        self._init_data(
            password, tags, frequent_tags, created_at, updated_at, is_edit, is_password_masked,
        )  # 1. 规整业务入参与默认配置
        self._init_ui()  # 2. 构建界面骨架与堆叠子页
        self._apply_style()  # 3. 计算并渲染弹窗底层背景与分段切换样式
        self._init_connections()  # 4. 挂载用户交互信号槽

    # ============================== 数据与状态初始化 ==============================

    def _init_data(
            self,
            password: str,
            tags: list[str] | None,
            frequent_tags: dict[str, int] | None,
            created_at: str,
            updated_at: str,
            is_edit: bool,
            is_password_masked: bool,
    ) -> None:
        """
        集中清洗入参、回退全局默认配置并初始化内部状态。

        :param password: 初始回显密码内容
        :param tags: 初始回显标签列表（若为 None 且为新增模式，则拉取全局设置兜底）
        :param frequent_tags: 常用标签与统计频次字典映射
        :param is_edit: 是否处于编辑既有密码的模式
        :param is_password_masked: 是否遵循主界面开启密文等长遮罩防窥
        """
        self._is_edit: bool = is_edit  # 是否处于编辑模式
        self._init_password: str = password  # 初始回显密码
        self._created_at: str = created_at or "未知"
        self._updated_at: str = updated_at or "从未使用"
        self._frequent_tags: dict[str, int] = frequent_tags or {}  # 常用标签推荐字典
        self._current_mode: str = "single"  # 当前激活的模式（"single" 或 "batch"）
        self.result_entries: list[tuple[str, list[str]]] = []  # 最终导出的清洗数据

        self._is_pwd_visible: bool = not is_password_masked  # 1. 密文显示状态联动（主界面遮罩开启时，输入框默认隐藏明文）

        if tags is not None:  # 2. 单条录入初始标签推导（若传入显式标签则采纳，新增模式则拉取全局配置）
            self._init_tags: list[str] = tags
        elif not self._is_edit:
            default_single = getattr(config.settings, "general_pwd_default_tag_single", "manual")
            self._init_tags = [default_single] if default_single else []
        else:
            self._init_tags = []

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        构建弹窗整体骨架并装配各功能分区。
        """
        title = PasswordDialogText.TITLE_EDIT if self._is_edit else PasswordDialogText.TITLE_ADD
        self.setWindowTitle(title)
        self.setFixedWidth(490)  # 锁定弹窗宽度，避免单条与批量页面切换时发生横向抖动

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(14)
        main_layout.setContentsMargins(24, 22, 24, 22)

        main_layout.addWidget(SubtitleLabel(title, self))  # 添加顶部主要标题文字

        # -------------------- 1. 元数据信息区（仅编辑模式） --------------------

        if self._is_edit:
            metadata = QWidget(self)
            metadata_layout = QVBoxLayout(metadata)
            metadata_layout.setContentsMargins(10, 8, 10, 8)  # 收紧内边距，使时间元信息与主表单保持视觉层级区分
            metadata_layout.setSpacing(4)
            metadata_layout.addWidget(CaptionLabel(
                f"{PasswordDialogText.LABEL_CREATED_AT}：{self._created_at}", metadata,
            ))  # 展示条目创建时间
            metadata_layout.addWidget(CaptionLabel(
                f"{PasswordDialogText.LABEL_LAST_USED_AT}：{self._updated_at}", metadata,
            ))  # 展示最近使用/更新时间
            main_layout.addWidget(metadata)

        # -------------------- 2. 顶部模式分段切换器（仅新增模式） --------------------

        if not self._is_edit:
            self._init_switcher(main_layout)  # 仅新增场景支持单条与批量切换，编辑模式锁定单条

        # -------------------- 3. 堆叠多页核心容器 --------------------

        self.stacked_widget = QStackedWidget(self)
        self.stacked_widget.addWidget(self._create_single_page())  # 单条精准录入页
        if not self._is_edit:
            self.stacked_widget.addWidget(self._create_batch_page())  # 批量多行导入页
        main_layout.addWidget(self.stacked_widget)

        # -------------------- 4. 底部操作按钮栏 --------------------

        self._init_bottom_bar(main_layout)  # 挂载确认/取消等主操作按钮

    def _init_switcher(self, parent_layout: QVBoxLayout) -> None:
        """
        构建顶部胶囊分段模式切换器。

        :param parent_layout: 宿主垂直布局容器指针
        """
        self.switcher_widget = QWidget(self)
        self.switcher_widget.setFixedHeight(34)  # 约束切换容器高度

        switcher_layout = QHBoxLayout(self.switcher_widget)
        switcher_layout.setContentsMargins(3, 3, 3, 3)  # 内圈微边距实现外框包裹感
        switcher_layout.setSpacing(4)  # 胶囊按钮间隙

        self.btn_tab_single = PushButton(PasswordDialogText.TAB_SINGLE, self.switcher_widget)  # 单条录入切换按钮
        self.btn_tab_single.setFixedHeight(28)
        self.btn_tab_single.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_tab_batch = PushButton(PasswordDialogText.TAB_BATCH, self.switcher_widget)  # 批量导入切换按钮
        self.btn_tab_batch.setFixedHeight(28)
        self.btn_tab_batch.setCursor(Qt.CursorShape.PointingHandCursor)

        switcher_layout.addWidget(self.btn_tab_single)
        switcher_layout.addWidget(self.btn_tab_batch)
        parent_layout.addWidget(self.switcher_widget)

    def _create_single_page(self) -> QWidget:
        """
        构建单条录入模式分页容器。

        :return: 装配好单条录入组件的分页 QWidget
        """
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)  # 子页面无须外边距
        layout.setSpacing(12)

        # -------------------- 密码输入容器 --------------------

        pwd_box = QWidget(page)  # 密码输入容器
        pwd_box.setFixedHeight(38)
        pwd_box_layout = QHBoxLayout(pwd_box)
        pwd_box_layout.setContentsMargins(0, 0, 0, 0)
        pwd_box_layout.setSpacing(6)

        self.input_pwd = QLineEdit(pwd_box)
        self.input_pwd.setText(self._init_password)  # 回显初始密码
        self.input_pwd.setPlaceholderText(PasswordDialogText.INPUT_PWD_PLACEHOLDER)
        self.input_pwd.setFixedHeight(38)

        if self._is_pwd_visible:  # 根据初始明密文状态同步输入框回显模式与按钮图标
            self.input_pwd.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btn_toggle_pwd = TransparentToolButton(FIF.VIEW, pwd_box)
        else:
            self.input_pwd.setEchoMode(QLineEdit.EchoMode.Password)
            self.btn_toggle_pwd = TransparentToolButton(FIF.HIDE, pwd_box)

        self.btn_toggle_pwd.setFixedSize(34, 34)
        self.btn_toggle_pwd.setToolTip(PasswordDialogText.TOOLTIP_TOGGLE_PWD)

        pwd_box_layout.addWidget(self.input_pwd)
        pwd_box_layout.addWidget(self.btn_toggle_pwd)
        layout.addWidget(pwd_box)

        # -------------------- 标签输入容器 --------------------

        self.input_tags = TagInputBox(tags=self._init_tags, parent=page)  # 默认回显初始标签
        layout.addWidget(self.input_tags)

        # -------------------- 常用标签推荐条 --------------------

        if self._frequent_tags:
            self._init_frequent_bar(layout, page)

        return page

    def _init_frequent_bar(self, parent_layout: QVBoxLayout, parent_widget: QWidget) -> None:
        """
        构建常用高频标签推荐条。

        :param parent_layout: 宿主分页垂直布局容器
        :param parent_widget: 宿主分页控件指针
        """
        container = QWidget(parent_widget)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(6)

        self._freq_title_label = CaptionLabel(PasswordDialogText.FREQ_HEADER_TITLE, container)  # 区域说明副标题
        dark = isDarkTheme()
        freq_color = "#AAAAAA" if dark else "#666666"
        self._freq_title_label.setStyleSheet(f"color: {freq_color}; font-weight: 500;")
        layout.addWidget(self._freq_title_label)

        chips_widget = QWidget(container)  # 流式胶囊承载容器
        flow = FlowLayout(chips_widget, needAni=False)  # 禁用动画提升弹窗呈现响应速度
        flow.setContentsMargins(0, 0, 0, 0)
        flow.setSpacing(6)

        for tag_name, count in list(self._frequent_tags.items())[:8]:  # 仅截取前 8 个常用标签
            btn = PillPushButton(tag_name, chips_widget)
            btn.setFixedHeight(26)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(PasswordDialogText.FREQ_TOOLTIP_COUNT.format(count=count))
            btn.clicked.connect(lambda _, t=tag_name: self.input_tags.add_tag(t))  # 点击追加到标签框
            flow.addWidget(btn)

        layout.addWidget(chips_widget)
        parent_layout.addWidget(container)

    def _create_batch_page(self) -> QWidget:
        """
        构建批量多行导入分页容器。

        :return: 装配好多行文本输入与批量标签的分页 QWidget
        """
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.batch_text_edit = PlainTextEdit(page)  # 多行密码粘贴纯文本框
        self.batch_text_edit.setPlaceholderText(PasswordDialogText.BATCH_TEXT_PLACEHOLDER)
        self.batch_text_edit.setFixedHeight(120)  # 限制多行输入框纵向高度
        layout.addWidget(self.batch_text_edit)

        layout.addWidget(CaptionLabel(PasswordDialogText.BATCH_TAG_HINT, page))  # 批量统一归类标签输入项

        default_batch = getattr(config.settings, "general_pwd_default_tag_batch", "batch")  # 读取全局设置中的批量默认标签并初始化
        init_batch_tags = [default_batch] if default_batch else []
        self.batch_tags_input = TagInputBox(tags=init_batch_tags, parent=page)  # 默认附带 batch 标识标签
        layout.addWidget(self.batch_tags_input)

        return page

    def _init_bottom_bar(self, parent_layout: QVBoxLayout) -> None:
        """
        构建底部确定与取消操作栏。

        :param parent_layout: 宿主垂直布局容器指针
        """
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch(1)  # 弹性垫片将操作按钮右对齐

        self.btn_cancel = PushButton(PasswordDialogText.BTN_CANCEL, self)
        self.btn_confirm = PrimaryPushButton(PasswordDialogText.BTN_CONFIRM, self)

        bottom_layout.addWidget(self.btn_cancel)
        bottom_layout.addWidget(self.btn_confirm)
        parent_layout.addLayout(bottom_layout)

    # ============================== 样式渲染 ==============================

    def _apply_style(self) -> None:
        """
        根据当前深浅主题动态渲染弹窗底层背景、常用标签提示文字以及分段切换器样式。
        """
        dark = isDarkTheme()
        bg_color = "#202020" if dark else "#F3F3F3"
        border_color = "rgba(255, 255, 255, 0.08)" if dark else "rgba(0, 0, 0, 0.08)"
        text_color = "#FFFFFF" if dark else "#000000"

        self.setStyleSheet(f"""
            PasswordDialog {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                color: {text_color};
            }}
        """)  # 渲染弹窗窗口底色与边框

        if self._freq_title_label:  # 动态刷新常用标签标题文字颜色
            freq_color = "#AAAAAA" if dark else "#666666"
            self._freq_title_label.setStyleSheet(f"color: {freq_color}; font-weight: 500;")

        if self._is_edit or not hasattr(self, "switcher_widget"):  # 刷新分段切换器样式（仅新增模式存在）
            return

        container_bg = "rgba(255, 255, 255, 0.05)" if dark else "rgba(0, 0, 0, 0.04)"
        active_bg = "#0078D4"
        inactive_bg = "transparent"
        inactive_text = "#CCCCCC" if dark else "#666666"

        self.switcher_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {container_bg};
                border-radius: 6px;
            }}
        """)

        if self._current_mode == "single":
            self.btn_tab_single.setStyleSheet(
                f"background-color: {active_bg}; color: white; font-weight: bold; border-radius: 4px; border: none;"
            )
            self.btn_tab_batch.setStyleSheet(
                f"background-color: {inactive_bg}; color: {inactive_text}; border-radius: 4px; border: none;"
            )
        else:
            self.btn_tab_single.setStyleSheet(
                f"background-color: {inactive_bg}; color: {inactive_text}; border-radius: 4px; border: none;"
            )
            self.btn_tab_batch.setStyleSheet(
                f"background-color: {active_bg}; color: white; font-weight: bold; border-radius: 4px; border: none;"
            )

    # ============================== 事件与信号槽 ==============================

    def _init_connections(self) -> None:
        """
        挂载表单提交、显隐切换、模式切换及全局主题联动信号槽。
        """
        self.btn_cancel.clicked.connect(self.reject)  # 取消按钮关闭弹窗
        self.btn_confirm.clicked.connect(self._on_confirm)  # 确认按钮触发校验与提交
        self.input_pwd.returnPressed.connect(self._on_confirm)  # 密码框回车快捷提交
        self.btn_toggle_pwd.clicked.connect(self._toggle_pwd_visibility)  # 显隐切换按钮

        if not self._is_edit:  # 模式切换事件（仅在新增模式绑定）
            self.btn_tab_single.clicked.connect(lambda: self._switch_mode("single"))
            self.btn_tab_batch.clicked.connect(lambda: self._switch_mode("batch"))

        try:
            qconfig.themeChanged.connect(self._apply_style)  # 全局主题变更时实时重绘整体弹窗样式
        except AttributeError:
            pass

    def _toggle_pwd_visibility(self) -> None:
        """
        切换单条密码输入框的明密文回显模式。
        """
        self._is_pwd_visible = not self._is_pwd_visible  # 翻转可见状态标志

        if self._is_pwd_visible:
            self.input_pwd.setEchoMode(QLineEdit.EchoMode.Normal)  # 切为明文
            self.btn_toggle_pwd.setIcon(FIF.VIEW)
        else:
            self.input_pwd.setEchoMode(QLineEdit.EchoMode.Password)  # 切为密文
            self.btn_toggle_pwd.setIcon(FIF.HIDE)

    def _switch_mode(self, mode: str) -> None:
        """
        切换单条/批量录入分页并更新分段按钮样式。

        :param mode: 目标模式标识（"single" 或 "batch"）
        """
        if self._current_mode != mode:
            self._current_mode = mode
            self._apply_style()  # 重绘分段切换器 QSS
            self.stacked_widget.setCurrentIndex(1 if mode == "batch" else 0)  # 翻转多页容器索引

    def _on_confirm(self) -> None:
        """
        校验输入合法性并生成待提交数据条目列表。
        """
        # -------------------- 分支 1: 批量导入模式校验与解析 --------------------

        if self._current_mode == "batch":
            raw_text = self.batch_text_edit.toPlainText().strip()
            lines = [line.strip() for line in raw_text.splitlines() if line.strip()]  # 按行切分并滤除纯空白行

            if not lines:
                InfoBar.warning(
                    PasswordDialogText.ERR_EMPTY_PWD_TITLE,
                    PasswordDialogText.ERR_EMPTY_BATCH_CONTENT,
                    parent=self,
                    position=InfoBarPosition.TOP,
                    duration=2000,
                )
                return

            default_batch = getattr(config.settings, "general_pwd_default_tag_batch", "batch")  # 未设标签时回落兜底标签
            batch_tags = self.batch_tags_input.get_tags() or ([default_batch] if default_batch else [])  # 导出每行独立的条目
            self.result_entries = [(line, batch_tags) for line in lines]
            self.accept()
            return

        # -------------------- 分支 2: 单条录入模式校验与解析 --------------------

        pwd = self.input_pwd.text().strip()
        if not pwd:
            InfoBar.warning(
                PasswordDialogText.ERR_EMPTY_PWD_TITLE,
                PasswordDialogText.ERR_EMPTY_PWD_CONTENT,
                parent=self,
                position=InfoBarPosition.TOP,
                duration=2000,
            )
            return

        default_single = getattr(config.settings, "general_pwd_default_tag_single", "manual")  # 未设标签时回落兜底标签
        tags = self.input_tags.get_tags() or ([default_single] if default_single else [])
        self.result_entries = [(pwd, tags)]  # 封装单个条目元组
        self.accept()

    # ============================== 业务操作接口 ==============================

    def get_entries(self) -> list[tuple[str, list[str]]]:
        """
        获取对话框清洗后的密码条目集合。

        :return: (密码文本, 标签列表) 构成的元组列表
        """
        return self.result_entries
