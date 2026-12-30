from pathlib import Path

from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    Action, FluentIcon as FIF, LineEdit, RoundMenu, SplitPushButton, TransparentToolButton,
)

from app.constants import PathListCardText


class PathListCard(QWidget):
    """
    动态源目标路径列表组件。

    负责处理多源文件与目录的批量录入、输入清理、动态增删行、文件/目录选择以及路径回填等交互操作。
    支持拖拽文件到指定输入行进行定向替换，或拖拽到空白/添加区域进行批量追加。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化路径列表组件。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(parent=parent)

        self.setAcceptDrops(True)  # 启用组件自身的文件拖拽接收，支持精准行列命中
        self._path_rows: list[tuple[QWidget, LineEdit]] = []  # 缓存行容器控件与对应输入框元组

        self._init_ui()

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        初始化路径列表的整体布局，并创建首个主输入行。
        """
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)

        self._add_row(is_primary=True)  # 首行始终保留，并提供新增路径行的按钮

    def _add_row(self, is_primary: bool = False, initial_text: str = "") -> LineEdit:
        """
        向路径列表中追加一行新的路径输入组件。

        :param is_primary: 是否为首行；首行显示新增按钮，扩展行显示删除按钮
        :param initial_text: 输入框的初始路径内容
        :return: 新建行对应的 LineEdit 输入框实例
        """
        row_widget = QWidget(self)
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)

        # -------------------- 路径输入框 --------------------

        line_edit = LineEdit(row_widget)
        line_edit.setPlaceholderText(PathListCardText.SRC_PLACEHOLDER)
        line_edit.setClearButtonEnabled(True)  # 开启右侧快捷清除小按钮，提升操作便利性
        line_edit.setText(initial_text)
        row_layout.addWidget(line_edit, 1)

        # -------------------- 浏览拆分按钮 --------------------

        btn_browse = SplitPushButton(PathListCardText.BTN_BROWSE, row_widget)
        btn_browse.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        btn_browse.clicked.connect(lambda: self._choose_files(line_edit))

        if hasattr(btn_browse, "button"):  # 左侧主按钮提示：选择文件并支持多选
            btn_browse.button.setToolTip(PathListCardText.TIP_BROWSE_MAIN)

        if hasattr(btn_browse, "dropButton"):  # 右侧下拉按钮提示：打开更多选择操作
            btn_browse.dropButton.setToolTip(PathListCardText.TIP_BROWSE_DROP)

        # -------------------- 下拉菜单 --------------------

        browse_menu = RoundMenu(parent=row_widget)
        action_choose_dir = Action(FIF.FOLDER, PathListCardText.MENU_CHOOSE_FOLDER, browse_menu)
        action_choose_dir.triggered.connect(lambda: self._choose_directory(line_edit))
        browse_menu.addAction(action_choose_dir)

        btn_browse.setFlyout(browse_menu)
        row_layout.addWidget(btn_browse)

        # -------------------- 行操作按钮 --------------------

        if is_primary:  # 首行固定保留，仅提供新增操作
            btn_add = TransparentToolButton(FIF.ADD, row_widget)
            btn_add.setToolTip(PathListCardText.TIP_ADD_ROW)
            btn_add.clicked.connect(lambda: self._add_row(is_primary=False))
            row_layout.addWidget(btn_add)
        else:  # 扩展行允许单独删除
            btn_remove = TransparentToolButton(FIF.REMOVE, row_widget)
            btn_remove.setToolTip(PathListCardText.TIP_REMOVE_ROW)
            btn_remove.clicked.connect(lambda: self._remove_row(row_widget))
            row_layout.addWidget(btn_remove)

        self._layout.addWidget(row_widget)  # 将新建行加入布局与缓存
        self._path_rows.append((row_widget, line_edit))

        return line_edit

    def _remove_row(self, target_widget: QWidget) -> None:
        """
        从路径列表中移除指定的输入行。

        :param target_widget: 待移除的行容器控件
        """
        for index, (widget, _) in enumerate(self._path_rows):
            if widget == target_widget:
                target_widget.hide()  # 立即隐藏防止界面重排残影
                self._layout.removeWidget(target_widget)  # 从界面布局中移除控件

                target_widget.setParent(None)  # 解除父级依附
                target_widget.deleteLater()  # 延迟销毁 Qt 控件，避免当前信号处理过程中立即释放对象
                self._path_rows.pop(index)  # 同步移除内部行缓存
                break

    # ============================== 拖拽文件支持 ==============================

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        """
        处理文件拖拽进入视图事件。

        当拖拽的数据载荷中包含有效的 URL（文件路径）时，接受该拖拽动作以允许放置。

        :param event: 拖拽进入事件对象指针
        """
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        """
        处理文件放置事件，并将路径批量分发至路径列表组件。

        若拖拽至特定输入行上，则定向替换/填充该行；若拖拽至空白或添加区域，则批量追加新行。

        :param event: Qt 文件拖放事件
        """
        urls = event.mimeData().urls()
        if not urls:
            return

        dropped_paths = [str(Path(url.toLocalFile())) for url in urls]  # 将 Qt URL 转换为本地文件系统路径
        pos = event.position().toPoint()

        target_line = None  # 仅当鼠标落在“具体的 LineEdit 输入框控件内”时才视为定向替换
        for widget, line_edit in self._path_rows:
            local_pos = line_edit.mapFrom(self, pos)  # 将全局坐标映射到 line_edit 自身的局部坐标
            if line_edit.rect().contains(local_pos):
                target_line = line_edit
                break

        if target_line is not None and target_line.text().strip():  # 只有对准已有内容的输入框释放时，才替换该行
            self.append_batch_paths(dropped_paths, base_line=target_line, replace_target=True)
        else:  # 其它所有情况（拖到按钮上、空白间隙、或所有行都满时）：其它所有情况（拖到按钮上、空白间隙、或所有行都满时）：
            self.append_batch_paths(dropped_paths, base_line=None, replace_target=False)

    # ============================== 路径选择弹窗 ==============================

    def _choose_files(self, target_line: LineEdit) -> None:
        """
        打开源目标选择菜单，允许选择文件或目录。

        文件选择支持多选并批量回填；目录选择沿用现有目录对话框，填入当前行。
        """
        selected_files, _ = QFileDialog.getOpenFileNames(
            self,
            PathListCardText.DIALOG_CHOOSE_FILES_TITLE,
            "",
            PathListCardText.DIALOG_CHOOSE_FILES_FILTER,
        )

        if selected_files:
            self.append_batch_paths(selected_files, base_line=target_line, replace_target=True)

    def _choose_directory(self, target_line: LineEdit) -> None:
        """
        打开文件夹选择对话框，并将选中的目录路径填入当前输入行。

        :param target_line: 触发浏览操作的目标输入框
        """
        selected_directory = QFileDialog.getExistingDirectory(
            self, PathListCardText.DIALOG_CHOOSE_FOLDER_TITLE
        )

        if selected_directory:
            target_line.setText(selected_directory)

    # ============================== 对外公共接口 ==============================

    def get_source_paths(self) -> list[str]:
        """
        获取当前列表中所有非空的有效源路径。

        自动去除路径首尾空白字符以及包围路径的单、双引号。

        :return: 清洗后的有效源路径列表
        """
        valid_paths: list[str] = []

        for _, line_widget in self._path_rows:
            cleaned_text = line_widget.text().strip().strip('"').strip("'")
            if cleaned_text:  # 忽略空输入行，只保留实际填写的路径
                valid_paths.append(cleaned_text)

        return valid_paths

    def clear(self) -> None:
        """
        清空当前路径列表。

        保留首行输入框，仅删除后续动态创建的扩展行，并将首行输入内容重置为空。
        """
        if len(self._path_rows) > 1:
            for widget, _ in self._path_rows[1:]:  # 批量切片移除扩展行，时间复杂度降至 O(N)，避免多次回溯遍历
                widget.hide()
                self._layout.removeWidget(widget)
                widget.setParent(None)
                widget.deleteLater()

            self._path_rows = [self._path_rows[0]]

        if self._path_rows:  # 清空首行输入内容
            _, first_line = self._path_rows[0]
            first_line.clear()

    def append_batch_paths(
            self, paths: list[str],
            base_line: LineEdit | None = None,
            replace_target: bool = False
    ) -> None:
        """
        批量填充源路径。

        若指定 base_line 且 replace_target 为 True，则优先强制替换该目标行；
        否则若指定 base_line，从此行顺序回填；若未指定 base_line，自动寻找已有空行，用尽后动态追加新行。

        :param paths: 待录入的本地路径列表，可包含文件或目录
        :param base_line: 优先填充的目标输入框
        :param replace_target: 是否强制替换目标行内容
        """
        if not paths:
            return

        paths_to_lift = list(paths)  # 保持变量命名一致的副本

        if base_line is not None and replace_target:  # 如果指定了目标行并要求强制替换
            base_line.setText(paths_to_lift.pop(0))
            base_line = None  # 替换完成后，剩余路径走常规追加逻辑

        start_idx = 0  # 确定起始回填行在缓存列表中的索引位置
        if base_line is not None:
            for idx, (_, line) in enumerate(self._path_rows):
                if line is base_line:
                    start_idx = idx
                    break
        else:
            for idx, (_, line) in enumerate(self._path_rows):  # 未指定基准行时，定位到首个内容为空的输入行
                if not line.text().strip():
                    start_idx = idx
                    break

        curr_idx = start_idx  # 从目标行开始，顺序覆写现有行中的空白行
        while paths_to_lift and curr_idx < len(self._path_rows):
            _, target_line = self._path_rows[curr_idx]  # 解构取出当前行的 LineEdit，避开连续下标引发的静态分析误判
            if target_line.text().strip() and (base_line is None or curr_idx != start_idx):  # 若当前行已有文本，跳过并寻找下一行空位
                curr_idx += 1
                continue

            target_line.setText(paths_to_lift.pop(0))
            curr_idx += 1

        while paths_to_lift:  # 若现有行不足以容纳剩余全部路径，依次动态追加扩展行
            self._add_row(is_primary=False, initial_text=paths_to_lift.pop(0))
