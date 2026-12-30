from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QHeaderView, QTableWidgetItem, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    FluentIcon as FIF, InfoBar, InfoBarPosition, MessageBox, PrimaryPushButton, PushButton,
    SearchLineEdit, SubtitleLabel, TableWidget, TitleLabel, TransparentToolButton,
)

from app.components import PasswordDialog, TagBadge, TagsDialog
from app.constants import PasswordViewText
from common import config
from services import PasswordSchema, pw_service


class PasswordView(QFrame):
    """
    密码本管理主视图。

    负责全量密码条目的展现、检索过滤以及调用各业务弹窗进行增删改查。

    主要特性：
        1. 架构统一：严格遵循 _init_ui -> _load_cached_state -> _init_events 标准三段生命周期；
        2. 状态保护：状态加载先于事件绑定，避免首次界面装载触发意外的配置写盘；
        3. 状态记忆：严格联动 AppSettings.password_mask_enabled 记忆明文/密文防窥遮罩状态；
        4. 标签折叠：读取 AppSettings.password_max_visible_tags 限制单行默认展示的标签数量；
        5. 业务对接：无缝对接 services.pw_service 进行 YAML 持久化与标签聚合。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化密码本主视图。

        :param parent: 父级 Qt 控件指针
        """
        super().__init__(parent=parent)

        self.setObjectName("PasswordView")

        # ---------------- 数据与状态定义 ----------------

        self._is_masked: bool = False  # 密码明密文脱敏遮罩开关
        self._max_visible_tags: int = 2  # 表格单行最大允许展示的标签上限
        self._filtered_schemas: list[PasswordSchema] = []  # 当前检索过滤并用于渲染的排序数据集

        # ---------------- 初始化生命周期 ----------------

        self._init_ui()  # 1. 构建主界面骨架与子控件布局
        self._load_cached_state()  # 2. 状态恢复先于事件绑定，避免首次渲染触发写盘
        self._init_events()  # 3. 挂载用户交互信号槽

        self._refresh_table()  # 首次加载真实持久化数据

    def showEvent(self, event) -> None:
        """
        当视图每次变为可见（被切换到）时触发，自动重载并刷新表格数据，确保后台更新的命中次数和新收录的密码能实时同步到 UI 上。
        """
        super().showEvent(event)
        self._refresh_table()

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        构建主视图骨架并装配各功能分区。
        """
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setSpacing(16)
        self.main_layout.setContentsMargins(32, 24, 32, 24)

        self._init_header()  # 顶部主标题与数据统计栏
        self._init_toolbar()  # 操作与检索工具栏
        self._init_table()  # 数据呈现核心表格

    def _init_header(self) -> None:
        """
        构建顶部主标题与右侧总计条目数标签。
        """
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        self.title_label = TitleLabel(PasswordViewText.PAGE_TITLE, self)
        self.count_label = SubtitleLabel(PasswordViewText.TOTAL_COUNT.format(count=0), self)
        self.count_label.setStyleSheet("color: #888888; font-size: 14px;")

        header_layout.addWidget(self.title_label)
        header_layout.addStretch(1)  # 弹性垫片将统计文字推至最右侧
        header_layout.addWidget(self.count_label, 0, Qt.AlignmentFlag.AlignBottom)

        self.main_layout.addLayout(header_layout)

    def _init_toolbar(self) -> None:
        """
        构建操作工具栏（检索框、新增、标签管理、刷新、导出、遮罩切换）。
        """
        toolbar_layout = QHBoxLayout()
        toolbar_layout.setSpacing(10)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)

        self.search_edit = SearchLineEdit(self)  # 搜索过滤输入框（支持明文与标签混合检索）
        self.search_edit.setPlaceholderText(PasswordViewText.SEARCH_PLACEHOLDER)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setFixedWidth(280)
        toolbar_layout.addWidget(self.search_edit)

        toolbar_layout.addStretch(1)  # 垫片推开操作按钮组

        self.btn_toggle_mask = TransparentToolButton(FIF.VIEW, self)  # 防窥遮罩切换工具按钮
        self.btn_toggle_mask.setToolTip(PasswordViewText.TOOLTIP_TOGGLE_MASK)

        self.btn_refresh = TransparentToolButton(FIF.SYNC, self)  # 刷新按钮
        self.btn_refresh.setToolTip(PasswordViewText.TOOLTIP_REFRESH)

        self.btn_export = TransparentToolButton(FIF.DOCUMENT, self)  # 导出按钮
        self.btn_export.setToolTip(PasswordViewText.TOOLTIP_EXPORT)

        self.btn_tags = PushButton(FIF.TAG, PasswordViewText.BTN_TAG_MANAGE, self)  # 核心业务按钮
        self.btn_add = PrimaryPushButton(FIF.ADD, PasswordViewText.BTN_ADD, self)

        toolbar_layout.addWidget(self.btn_toggle_mask)  # 装配工具栏次级控件
        toolbar_layout.addWidget(self.btn_refresh)
        toolbar_layout.addWidget(self.btn_export)
        toolbar_layout.addSpacing(8)
        toolbar_layout.addWidget(self.btn_tags)
        toolbar_layout.addWidget(self.btn_add)

        self.main_layout.addLayout(toolbar_layout)

    def _init_table(self) -> None:
        """
        构建核心数据展示表格并设置列宽策略。
        """
        self.table = TableWidget(self)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            PasswordViewText.COL_INDEX,
            PasswordViewText.COL_PASSWORD,
            PasswordViewText.COL_TAGS,
            PasswordViewText.COL_COUNT,
            PasswordViewText.COL_ACTIONS,
        ])
        self.table.verticalHeader().hide()
        self.table.setSelectRightClickedRow(True)
        self.table.setBorderVisible(True)
        self.table.setBorderRadius(8)

        header = self.table.horizontalHeader()  # 表头列宽策略细化分配
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 60)

        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 200)

        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)  # 标签列弹性占满视窗

        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 100)

        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 140)

        self.main_layout.addWidget(self.table)

    # ============================== 状态恢复 ==============================

    def _load_cached_state(self) -> None:
        """
        从全局配置安全恢复持久化状态。
        """
        self._is_masked = getattr(config.settings, "password_mask_enabled", False)
        self._max_visible_tags = getattr(config.settings, "password_max_visible_tags", 2)

        self.btn_toggle_mask.setIcon(FIF.HIDE if self._is_masked else FIF.VIEW)  # 依据恢复的遮罩状态初始化按钮图标

    # ============================== 事件与信号槽 ==============================

    def _init_events(self) -> None:
        """
        挂载所有交互控件事件监听。
        """
        self.search_edit.textChanged.connect(self._on_search)  # 检索输入即时过滤
        self.btn_toggle_mask.clicked.connect(self._toggle_mask)  # 防窥遮罩一键切换
        self.btn_refresh.clicked.connect(self._refresh_table)  # 手动刷新表格
        self.btn_export.clicked.connect(self._export_passwords)  # 导出密码本
        self.btn_add.clicked.connect(self._open_add_dialog)  # 呼出新增/批量导入弹窗
        self.btn_tags.clicked.connect(self._open_tags_dialog)  # 呼出全局标签管理弹窗

    def _toggle_mask(self) -> None:
        """
        切换全局防窥遮罩，并通过 config 统一接口安全持久化写回。
        """
        self._is_masked = not self._is_masked

        if hasattr(config, "update_setting"):
            config.update_setting("password_mask_enabled", self._is_masked)
        else:
            setattr(config.settings, "password_mask_enabled", self._is_masked)
            if hasattr(config, "save"):
                config.save()
            elif hasattr(config.settings, "save"):
                config.settings.save()

        self.btn_toggle_mask.setIcon(FIF.HIDE if self._is_masked else FIF.VIEW)
        self._render_table()  # 仅刷新重绘表格，不重复读盘

    def _on_search(self, text: str) -> None:
        """
        响应搜索栏输入，过滤密码或标签并重绘表格。

        :param text: 用户输入的搜索文本
        """
        keyword = text.strip().lower()
        all_schemas = sorted(
            pw_service.password_map.values(),
            key=lambda s: s.hit_count,
            reverse=True,
        )  # 默认按命中频次倒序排列

        if not keyword:  # 无搜索词时展示全量实体
            self._filtered_schemas = all_schemas
            self.count_label.setText(PasswordViewText.TOTAL_COUNT.format(count=len(all_schemas)))
        else:
            self._filtered_schemas = []
            for schema in all_schemas:
                tags_str = " ".join(schema.tags).lower()
                if keyword in schema.value.lower() or keyword in tags_str:  # 模糊匹配密码或标签
                    self._filtered_schemas.append(schema)

            self.count_label.setText(
                PasswordViewText.MATCHED_COUNT.format(
                    count=len(self._filtered_schemas), total=len(all_schemas)
                )
            )

        self._render_table()

    # ============================== 数据加载与表格渲染 ==============================

    def _refresh_table(self) -> None:
        """
        重新从文件重载密码本数据并重绘表格视图。
        """
        pw_service.load()
        self._on_search(self.search_edit.text())

    def _render_table(self) -> None:
        """
        根据过滤后的实体数据集逐行装配表格单元格。

        序号列、密码列、计数列全部采用原生 QTableWidgetItem 渲染，彻底实现像素级垂直绝对对齐。
        """
        self.table.clearContents()  # 彻底清除旧单元格与其子组件，彻底根治错位问题
        self.table.setRowCount(len(self._filtered_schemas))

        for row_idx, schema in enumerate(self._filtered_schemas):
            self.table.setRowHeight(row_idx, 46)

            item_idx = QTableWidgetItem(str(row_idx + 1))  # 1. 序号列
            item_idx.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_idx.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(row_idx, 0, item_idx)

            disp_text = "•" * 8 if self._is_masked else (schema.value or PasswordViewText.LABEL_EMPTY_PWD)  # 2. 密码列
            item_pwd = QTableWidgetItem(disp_text)
            item_pwd.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            item_pwd.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(row_idx, 1, item_pwd)

            self.table.setCellWidget(
                row_idx, 2, self._create_tags_cell(schema.tags)
            )  # 3. 标签列

            item_count = QTableWidgetItem(str(schema.hit_count))  # 4. 计数列
            item_count.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_count.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(row_idx, 3, item_count)

            self.table.setCellWidget(
                row_idx, 4, self._create_actions_cell(schema.value, schema.tags)
            )  # 5. 操作按钮列（显式限定行高，装配复制、编辑、删除微工具）

    def _create_tags_cell(self, tags: list[str]) -> QWidget:
        """
        构建内嵌微徽章布局的标签单元格。

        :param tags: 关联标签列表
        :return: 装载好 TagBadge 的容器
        """
        cell = QWidget(self.table)
        cell.setFixedHeight(46)  # 锁死物理行高，防止受 TableWidget 内边距影响下沉
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        max_visible = self._max_visible_tags
        visible_tags = tags[:max_visible]
        overflow_tags = tags[max_visible:]  # 计算折叠剩余项

        for tag in visible_tags:  # 渲染截取范围内的主要标签微徽章
            layout.addWidget(TagBadge(tag, removable=False, parent=cell))

        if overflow_tags:  # 超出上限使用 TagBadge 自带的溢出气泡机制
            overflow_badge = TagBadge(
                text=f"+{len(overflow_tags)}",
                is_overflow=True,
                overflow_tags=overflow_tags,
                removable=False,
                parent=cell,
            )
            layout.addWidget(overflow_badge)

        layout.addStretch(1)  # 弹性垫片推到左侧，整齐美观
        return cell

    def _create_actions_cell(self, pwd: str, tags: list[str]) -> QWidget:
        """
        构建包含复制、编辑、删除的动作单元格。

        :param pwd: 关联的密码文本
        :param tags: 当前绑定的标签集合
        :return: 横向排列的工具按钮组容器
        """
        cell = QWidget(self.table)
        cell.setFixedHeight(46)  # 锁死物理行高，防止受 TableWidget 内边距影响下沉
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_copy = TransparentToolButton(FIF.COPY, cell)
        btn_copy.setToolTip(PasswordViewText.TOOLTIP_COPY)  # 复制按钮

        btn_edit = TransparentToolButton(FIF.EDIT, cell)
        btn_edit.setToolTip(PasswordViewText.TOOLTIP_EDIT)  # 编辑按钮

        btn_del = TransparentToolButton(FIF.DELETE, cell)
        btn_del.setToolTip(PasswordViewText.TOOLTIP_DELETE)  # 删除按钮

        self._bind_action_buttons(btn_copy, btn_edit, btn_del, pwd, tags)  # 提取独立方法绑定信号槽，规避循环作用域捕获问题

        layout.addWidget(btn_copy)
        layout.addWidget(btn_edit)
        layout.addWidget(btn_del)

        return cell

    def _bind_action_buttons(
            self,
            btn_copy: TransparentToolButton,
            btn_edit: TransparentToolButton,
            btn_del: TransparentToolButton,
            pwd: str,
            tags: list[str],
    ) -> None:
        """
        安全绑定动作栏按钮点击事件，切断循环闭包引用。

        :param btn_copy: 复制按钮
        :param btn_edit: 编辑按钮
        :param btn_del: 删除按钮
        :param pwd: 目标密码
        :param tags: 目标标签列表
        """
        target_pwd = pwd
        target_tags = list(tags)

        btn_copy.clicked.connect(lambda: self._copy_password(target_pwd))
        btn_edit.clicked.connect(lambda: self._open_edit_dialog(target_pwd, target_tags))
        btn_del.clicked.connect(lambda: self._confirm_delete(target_pwd))

    # ============================== 业务操作与对话框 ==============================

    def _export_passwords(self) -> None:
        """
        导出当前密码库至纯文本文件（带分类标签注释）。
        """
        all_schemas = list(pw_service.password_map.values())
        if not all_schemas:
            InfoBar.warning(
                title="",
                content=PasswordViewText.EXPORT_EMPTY_WARNING,
                parent=self,
                position=InfoBarPosition.TOP,
                duration=2000,
            )
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            PasswordViewText.EXPORT_DIALOG_TITLE,
            PasswordViewText.EXPORT_DEFAULT_FILENAME,
            PasswordViewText.EXPORT_FILE_FILTER,
        )
        if not file_path:
            return

        try:
            lines: list[str] = []
            for schema in all_schemas:
                tags_str = f" # [{', '.join(schema.tags)}]" if schema.tags else ""
                lines.append(f"{schema.value}{tags_str}")

            Path(file_path).write_text("\n".join(lines), encoding="utf-8")

            InfoBar.success(
                title=PasswordViewText.EXPORT_SUCCESS_TITLE,
                content=PasswordViewText.EXPORT_SUCCESS_CONTENT.format(count=len(all_schemas)),
                parent=self,
                position=InfoBarPosition.TOP,
                duration=3000,
            )
        except Exception as e:
            InfoBar.error(
                title=PasswordViewText.EXPORT_FAIL_TITLE,
                content=str(e),
                parent=self,
                position=InfoBarPosition.TOP,
                duration=3000,
            )

    def _copy_password(self, pwd: str) -> None:
        """
        复制真实密码至剪贴板。

        :param pwd: 待复制明文
        """
        clipboard = QGuiApplication.clipboard()
        if clipboard:
            clipboard.setText(pwd)
            InfoBar.success("", PasswordViewText.MSG_COPIED, parent=self, duration=1500)

    def _open_add_dialog(self) -> None:
        """
        打开新增与批量导入密码对话框，直接对接 pw_service.frequent()。
        """
        frequent_tags = pw_service.frequent(8)
        dlg = PasswordDialog(
            frequent_tags=frequent_tags,
            is_edit=False,
            is_password_masked=self._is_masked,  # 传入当前遮罩状态，保持明密文连通
            parent=self,
        )
        if not dlg.exec():
            return  # 用户取消提交

        entries = dlg.get_entries()
        for pwd, tags in entries:  # 遍历解析录入条目，对同名记录进行冲突合并检测
            if pw_service.exists(pwd):
                self._handle_duplicate_merge(pwd, tags)
            else:
                pw_service.add(value=pwd, tags=tags)

        self._refresh_table()

    def _open_edit_dialog(self, pwd: str, tags: list[str]) -> None:
        """
        打开单条记录编辑对话框。

        :param pwd: 原密码明文
        :param tags: 原标签集合
        """
        schema = pw_service[pwd]
        dlg = PasswordDialog(
            password=pwd,
            tags=tags,
            created_at=schema.created_at,
            updated_at=schema.updated_at,
            is_edit=True,
            is_password_masked=self._is_masked,  # 传入当前遮罩状态
            parent=self,
        )
        if not dlg.exec():
            return  # 用户放弃编辑

        entries = dlg.get_entries()
        if not entries:
            return

        new_pwd, new_tags = entries[0]
        if new_pwd == pwd:
            pw_service.update(value=pwd, tags=new_tags)  # 仅修改标签
        else:
            old_schema = pw_service[pwd]  # 修改了密码文本：保留原记录统计与时间信息
            hit_count = old_schema.hit_count
            created_at = old_schema.created_at
            updated_at = old_schema.updated_at

            pw_service.remove(pwd)
            pw_service.add(value=new_pwd, tags=new_tags)

            new_schema = pw_service[new_pwd]  # 恢复原有统计信息并保存
            new_schema.hit_count = hit_count
            new_schema.created_at = created_at
            new_schema.updated_at = updated_at
            pw_service.save()

        self._refresh_table()

    def _handle_duplicate_merge(self, pwd: str, new_tags: list[str]) -> None:
        """
        处理同名密码重复录入，提示标签合并。

        :param pwd: 冲突的密码
        :param new_tags: 试图录入的新标签列表
        """
        old_tags = pw_service[pwd].tags
        msg = PasswordViewText.MERGE_CONFIRM_CONTENT.format(
            pwd=pwd,
            old_tags=", ".join(old_tags) if old_tags else PasswordViewText.LABEL_EMPTY_TAGS,
            new_tags=", ".join(new_tags) if new_tags else PasswordViewText.LABEL_EMPTY_TAGS,
        )

        confirm = MessageBox(PasswordViewText.MERGE_CONFIRM_TITLE, msg, self)
        if confirm.exec():  # 用户确认则执行标签集合并追加
            pw_service.update(value=pwd, append_tags=new_tags)

    def _confirm_delete(self, pwd: str) -> None:
        """
        触发二次确认并删除指定记录。

        :param pwd: 待删除密码明文
        """
        confirm = MessageBox(
            PasswordViewText.CONFIRM_DEL_TITLE,
            PasswordViewText.CONFIRM_DEL_CONTENT,
            self,
        )
        if confirm.exec():
            pw_service.remove(pwd)
            self._refresh_table()

    def _open_tags_dialog(self) -> None:
        """
        打开全局标签集中管理对话框。
        """
        tag_map: dict[str, dict] = {}
        for schema in pw_service.password_map.values():
            for t in schema.tags:
                if t not in tag_map:
                    tag_map[t] = {"tag": t, "count": 0, "passwords": []}
                tag_map[t]["count"] += 1
                tag_map[t]["passwords"].append(schema.value)

        stats = list(tag_map.values())

        dlg = TagsDialog(
            tags_stats=stats,
            is_password_masked=self._is_masked,
            on_delete_tag=self._on_tag_deleted_globally,
            on_rename_tag=self._on_tag_renamed_globally,
            parent=self,
        )
        dlg.exec()
        self._refresh_table()

    @staticmethod
    def _on_tag_deleted_globally(tag_name: str) -> None:
        """
        响应全局标签管理中删除某标签的回调，级联持久化。

        :param tag_name: 待抹除的标签名
        """
        for schema in list(pw_service.password_map.values()):
            if tag_name in schema.tags:
                pw_service.update(value=schema.value, remove_tags=tag_name)

    @staticmethod
    def _on_tag_renamed_globally(old_tag: str, new_tag: str) -> None:
        """
        响应全局标签管理中重命名某标签的回调，级联持久化。

        :param old_tag: 原标签名
        :param new_tag: 替换的新标签名
        """
        for schema in list(pw_service.password_map.values()):
            if old_tag in schema.tags:
                new_tags = [new_tag if t == old_tag else t for t in schema.tags]
                pw_service.update(value=schema.value, tags=new_tags)
