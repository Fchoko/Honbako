from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QHeaderView, QLabel, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    CaptionLabel, FluentIcon as FIF, Flyout, FlyoutAnimationType, FlyoutView, InfoBar, LineEdit, MessageBox,
    MessageBoxBase, PushButton, SearchLineEdit, SubtitleLabel, TableWidget, TransparentToolButton, isDarkTheme, qconfig,
)

from app.components.password.tag_badge import TagBadge
from app.constants import TagsDialogText


class TagsDialog(QDialog):
    """
    密码库标签全局管理模态弹窗。

    提供全量标签检索、关联密码气泡卡片预览、全局批量重命名以及解绑移除能力，并完美自适应深浅色主题切换。
    """

    def __init__(
            self,
            tags_stats: list[dict] | None = None,
            is_password_masked: bool = False,
            on_delete_tag: Callable[[str], None] | None = None,
            on_rename_tag: Callable[[str, str], None] | None = None,
            parent: QWidget | None = None,
    ) -> None:
        """
        初始化标签管理弹窗。

        :param tags_stats: 全量标签明细统计字典列表
        :param is_password_masked: 是否遵循主界面开启密文等长遮罩脱敏
        :param on_delete_tag: 标签解绑删除回调钩子
        :param on_rename_tag: 标签重命名回调钩子
        :param parent: 父级 Qt 控件指针
        """
        super().__init__(parent=parent)

        # ---------------- 数据与状态配置 ----------------

        self._all_tags: list[dict] = tags_stats or []  # 初始全量标签统计数据集
        self._filtered_tags: list[dict] = list(self._all_tags)  # 检索过滤后的展示列表
        self._is_password_masked: bool = is_password_masked  # 是否脱敏隐藏
        self.on_delete_tag: Callable[[str], None] | None = on_delete_tag  # 解绑回调
        self.on_rename_tag: Callable[[str, str], None] | None = on_rename_tag  # 重命名回调

        # ---------------- 基础控件属性 ----------------

        self.setObjectName("TagsDialog")  # 设置对象名称以便样式检索
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        # ---------------- 初始化生命周期 ----------------

        self._init_ui()  # 1. 构建各子控件并装配布局
        self._apply_style()  # 2. 渲染弹窗背景样式
        self._init_connections()  # 3. 挂载用户交互信号槽与主题联动
        self._refresh_table()  # 4. 首次全量刷新表格视图

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        构建弹窗整体骨架并装配各功能分区。
        """
        self.setWindowTitle(TagsDialogText.TITLE)
        self.resize(540, 500)  # 保持舒适的列表视窗尺寸

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(14)  # 功能块垂直间距
        main_layout.setContentsMargins(24, 22, 24, 22)  # 对话框四周标准留白

        self._init_header(main_layout)  # 顶部标题与功能说明
        self._init_search_bar(main_layout)  # 标签关键词搜索输入框
        self._init_table(main_layout)  # 标签明细数据表格
        self._init_bottom_bar(main_layout)  # 底部退出操作栏

    def _init_header(self, parent_layout: QVBoxLayout) -> None:
        """
        构建顶部标题与功能说明文字。

        :param parent_layout: 宿主垂直布局容器指针
        """
        parent_layout.addWidget(SubtitleLabel(TagsDialogText.SUBTITLE, self))
        parent_layout.addWidget(CaptionLabel(TagsDialogText.CONTENT, self))

    def _init_search_bar(self, parent_layout: QVBoxLayout) -> None:
        """
        构建搜索过滤输入框。

        :param parent_layout: 宿主垂直布局容器指针
        """
        self.search_edit = SearchLineEdit(self)
        self.search_edit.setPlaceholderText(TagsDialogText.SEARCH_PLACEHOLDER)
        self.search_edit.setClearButtonEnabled(True)  # 开启自带一键清空按钮
        parent_layout.addWidget(self.search_edit)

    def _init_table(self, parent_layout: QVBoxLayout) -> None:
        """
        构建标签统计与操作数据表格。

        :param parent_layout: 宿主垂直布局容器指针
        """
        self.table = TableWidget(self)
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels([
            TagsDialogText.HEADER_TAG,
            TagsDialogText.HEADER_COUNT,
            TagsDialogText.HEADER_ACTIONS,
        ])
        self.table.verticalHeader().hide()  # 隐藏行号表头
        self.table.setSelectRightClickedRow(True)  # 右键自动选中行
        self.table.setBorderVisible(True)
        self.table.setBorderRadius(6)

        header = self.table.horizontalHeader()  # 列宽策略分配
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # 标签名自适应拉伸
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)  # 关联数量固定宽
        self.table.setColumnWidth(1, 140)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)  # 操作列固定宽
        self.table.setColumnWidth(2, 90)

        parent_layout.addWidget(self.table)

    def _init_bottom_bar(self, parent_layout: QVBoxLayout) -> None:
        """
        构建底部关闭动作栏。

        :param parent_layout: 宿主垂直布局容器指针
        """
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch(1)  # 弹性垫片推至右侧

        self.btn_close = PushButton(TagsDialogText.BTN_CLOSE, self)
        bottom_layout.addWidget(self.btn_close)
        parent_layout.addLayout(bottom_layout)

    # ============================== 样式渲染 ==============================

    def _apply_style(self) -> None:
        """
        根据当前深浅主题动态渲染弹窗底层背景与边框。
        """
        dark = isDarkTheme()
        bg_color = "#202020" if dark else "#F3F3F3"
        border_color = "rgba(255, 255, 255, 0.08)" if dark else "rgba(0, 0, 0, 0.08)"
        text_color = "#FFFFFF" if dark else "#000000"

        self.setStyleSheet(f"""
            TagsDialog {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                color: {text_color};
            }}
        """)
        self._refresh_table()

    # ============================== 事件与信号槽 ==============================

    def _init_connections(self) -> None:
        """
        挂载检索过滤、窗口退出与全局主题变更事件。
        """
        self.search_edit.textChanged.connect(self._on_search_changed)  # 搜索词变动即时过滤
        self.btn_close.clicked.connect(self.accept)  # 点击关闭退出对话框
        try:
            qconfig.themeChanged.connect(self._apply_style)  # 全局主题切换时重绘窗口与表格色彩
        except AttributeError:
            pass

    def _on_search_changed(self, text: str) -> None:
        """
        响应搜索关键词变更事件，即时过滤数据集并重绘表格。

        :param text: 检索框输入的关键词
        """
        keyword = text.strip().lower()

        if not keyword:  # 空关键词时展示全量
            self._filtered_tags = list(self._all_tags)
        else:
            self._filtered_tags = [
                item for item in self._all_tags if keyword in item["tag"].lower()
            ]

        self._refresh_table()

    # ============================== 业务渲染与操作 ==============================

    def _refresh_table(self) -> None:
        """
        根据过滤结果重构并刷新表格各行控件单元格。
        """
        self.table.clearContents()  # 彻底清除旧单元格与其子组件，防止残留控件重叠
        self.table.setRowCount(len(self._filtered_tags))

        for row_idx, item in enumerate(self._filtered_tags):
            tag_name = item["tag"]
            count = item["count"]
            pwds = item.get("passwords", [])
            self.table.setRowHeight(row_idx, 42)  # 行高保持 42px 留白

            self.table.setCellWidget(row_idx, 0, self._create_badge_cell(tag_name))  # 胶囊微徽章列装配
            self.table.setCellWidget(row_idx, 1, self._create_count_cell(count, pwds))  # 数量胶囊列装配
            self.table.setCellWidget(row_idx, 2, self._create_action_cell(tag_name, count))  # 操作按钮列装配

    def _create_badge_cell(self, tag_name: str) -> QWidget:
        """
        构建标签微徽章单元格容器。

        :param tag_name: 标签名称文本
        :return: 包含微徽章的 QWidget 容器
        """
        cell = QWidget(self.table)
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(10, 0, 0, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(TagBadge(tag_name, removable=False, parent=cell))

        return cell

    def _create_count_cell(self, count: int, passwords: list[str]) -> QWidget:
        """
        构建关联数量胶囊单元格容器。

        :param count: 关联条目数量
        :param passwords: 涉及的密码字符串列表
        :return: 居中对齐的胶囊容器 QWidget
        """
        cell = QWidget(self.table)
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        badge = QWidget(cell)  # 构建计数交互胶囊
        badge.setFixedHeight(24)
        badge.setCursor(Qt.CursorShape.PointingHandCursor)
        badge.setToolTip(TagsDialogText.COUNT_BADGE_TOOLTIP)

        dark = isDarkTheme()
        text_color = "#0078D4" if not dark else "#4cc2ff"
        bg_color = "rgba(0, 120, 212, 0.08)" if not dark else "rgba(0, 120, 212, 0.16)"
        badge.setStyleSheet(f"""
            QWidget {{
                background-color: {bg_color};
                border-radius: 12px;
            }}
            QLabel {{
                color: {text_color};
                font-size: 11px;
                font-weight: 600;
            }}
        """)

        b_layout = QHBoxLayout(badge)
        b_layout.setContentsMargins(10, 0, 10, 0)
        b_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        b_layout.addWidget(QLabel(TagsDialogText.COUNT_SUFFIX.format(count=count), badge))

        self._bind_count_badge_event(badge, passwords)  # 闭包绑定当前 badge 实例与不可变密码元组快照
        layout.addWidget(badge)

        return cell

    def _bind_count_badge_event(self, badge: QWidget, passwords: list[str]) -> None:
        """
        为计数胶囊绑定点击展开浮窗事件。

        捕获不可变元组快照隔离作用域，消除可变对象实参及 IDE 未解析特性警告。

        :param badge: 目标胶囊微部件
        :param passwords: 涉及的密码字符串列表
        """
        passwords_snapshot = tuple(passwords)
        badge.mousePressEvent = lambda _: self._show_password_flyout(badge, list(passwords_snapshot))

    def _create_action_cell(self, tag_name: str, count: int) -> QWidget:
        """
        构建操作列单元格容器（包含重命名与删除按钮）。

        :param tag_name: 标签名称
        :param count: 关联数量
        :return: 操作按钮组 QWidget
        """
        cell = QWidget(self.table)
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_edit = TransparentToolButton(FIF.EDIT, cell)  # 编辑重命名按钮
        btn_edit.setFixedSize(28, 28)
        btn_edit.setToolTip(TagsDialogText.TOOLTIP_EDIT)
        btn_edit.clicked.connect(lambda _, t=tag_name, c=count: self._open_rename_dialog(t, c))

        btn_del = TransparentToolButton(FIF.DELETE, cell)  # 解绑删除按钮
        btn_del.setFixedSize(28, 28)
        btn_del.setToolTip(TagsDialogText.TOOLTIP_DELETE)
        btn_del.clicked.connect(lambda _, t=tag_name, c=count: self._confirm_delete_tag(t, c))

        layout.addWidget(btn_edit)
        layout.addWidget(btn_del)

        return cell

    def _show_password_flyout(self, target: QWidget, passwords: list[str]) -> None:
        """
        点击计数胶囊时呼出关联密码明细气泡卡片。

        :param target: 气泡吸附目标控件指针
        :param passwords: 涉及的密码字符串列表
        """
        if not passwords:
            return  # 无关联条目时不展示浮窗

        view = FlyoutView(title=TagsDialogText.FLYOUT_TITLE, content="", isClosable=False, parent=self.window())
        view.setFixedWidth(270)  # 保持卡片宽度紧凑

        container = QWidget(view)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        dark = isDarkTheme()
        bg = "rgba(255, 255, 255, 0.06)" if dark else "rgba(0, 0, 0, 0.04)"

        for pwd in passwords[:8]:  # 最多显示前 8 条，避免浮窗超出屏幕高度
            item = QWidget(container)
            item.setFixedHeight(30)
            item.setStyleSheet(f"background-color: {bg}; border-radius: 4px;")

            i_layout = QHBoxLayout(item)
            i_layout.setContentsMargins(8, 0, 4, 0)
            i_layout.setSpacing(6)

            is_empty_pwd = not pwd

            if self._is_password_masked:  # 脱敏状态下统一渲染 8 位等长掩码圆点
                disp_text = "●" * 8
            else:
                disp_text = TagsDialogText.EMPTY_PWD_PLACEHOLDER if is_empty_pwd else pwd

            lbl = QLabel(disp_text, item)
            if is_empty_pwd and not self._is_password_masked:
                lbl.setStyleSheet("color: #888888; font-style: italic; font-size: 12px;")
            else:
                lbl.setStyleSheet(f"color: {'#FFFFFF' if dark else '#1E1E1E'}; font-size: 12px; font-weight: 500;")

            i_layout.addWidget(lbl)
            i_layout.addStretch(1)

            if not self._is_password_masked:  # 仅在非脱敏（明文）状态下才提供复制明文按钮，脱敏状态下隐藏复制按钮
                btn_copy = TransparentToolButton(FIF.COPY, item)
                btn_copy.setFixedSize(22, 22)
                btn_copy.setIconSize(btn_copy.size() * 0.5)
                btn_copy.setToolTip(TagsDialogText.COPY_TOOLTIP)
                btn_copy.clicked.connect(lambda _, p=pwd: self._copy_text(p))
                i_layout.addWidget(btn_copy)

            layout.addWidget(item)

        if len(passwords) > 8:  # 超过 8 条展示折叠补充文案
            more_lbl = CaptionLabel(TagsDialogText.MORE_ITEMS_HINT.format(count=len(passwords) - 8), container)
            more_lbl.setStyleSheet("color: #888888; padding-left: 4px;")
            layout.addWidget(more_lbl)

        view.addWidget(container)
        Flyout.make(
            view=view,
            target=target,
            parent=self.window(),
            aniType=FlyoutAnimationType.PULL_UP,
            isDeleteOnClose=True,
        )

    def _copy_text(self, text: str) -> None:
        """
        复制真实明文至系统剪贴板并提示。

        :param text: 待复制的目标文本
        """
        clipboard = QGuiApplication.clipboard()
        if clipboard:
            clipboard.setText(text)
            InfoBar.success("", TagsDialogText.COPY_SUCCESS, parent=self.window(), duration=1000)

    def _open_rename_dialog(self, old_tag: str, count: int) -> None:
        """
        弹出内联对话框执行标签全局重命名。

        :param old_tag: 原标签名称
        :param count: 涉及记录数量
        """
        dlg = MessageBoxBase(self)
        dlg.widget.setFixedWidth(380)
        dlg.yesButton.setText(TagsDialogText.BTN_CONFIRM)
        dlg.cancelButton.setText(TagsDialogText.BTN_CANCEL)

        title_lbl = SubtitleLabel(TagsDialogText.RENAME_TITLE, dlg)
        content_lbl = CaptionLabel(TagsDialogText.RENAME_CONTENT.format(count=count), dlg)
        line_edit = LineEdit(dlg)
        line_edit.setText(old_tag)
        line_edit.setClearButtonEnabled(True)

        dlg.viewLayout.addWidget(title_lbl)
        dlg.viewLayout.addWidget(content_lbl)
        dlg.viewLayout.addWidget(line_edit)

        if dlg.exec():
            new_tag = line_edit.text().strip()
            if not new_tag or new_tag == old_tag:
                return  # 未修改或为空时不执行

            if self.on_rename_tag:  # 触发外部回调执行实际存储更新
                self.on_rename_tag(old_tag, new_tag)

            for item in self._all_tags:  # 同步更新当前对话框内部缓存
                if item["tag"] == old_tag:
                    item["tag"] = new_tag

            self._on_search_changed(self.search_edit.text())

    def _confirm_delete_tag(self, tag_name: str, count: int) -> None:
        """
        弹出二次确认对话框执行标签解绑。

        :param tag_name: 待解绑的标签名称
        :param count: 涉及记录数量
        """
        confirm_box = MessageBox(
            TagsDialogText.CONFIRM_DELETE_TITLE,
            TagsDialogText.CONFIRM_DELETE_CONTENT.format(tag=tag_name, count=count),
            self,
        )
        if not confirm_box.exec():
            return  # 用户取消操作

        if self.on_delete_tag:  # 触发外部回调执行实际解绑
            self.on_delete_tag(tag_name)

        self._all_tags = [item for item in self._all_tags if item["tag"] != tag_name]  # 同步更新内部缓存并刷新列表
        self._on_search_changed(self.search_edit.text())
