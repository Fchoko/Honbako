from PySide6.QtCore import (
    QEvent, QObject, Qt, Signal,
)
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget
from qfluentwidgets import (
    FlowLayout, SingleDirectionScrollArea, isDarkTheme, qconfig,
)

from app.components.password.tag_badge import TagBadge
from app.constants import TagInputBoxText


class TagInputBox(QWidget):
    """
    Fluent 流式标签输入与编辑容器组件。

    将可交互标签微徽章（TagBadge）与内联单行编辑框嵌入滚动流式容器中，提供高自由度的标签增删、键盘快捷操控与防死锁平滑多行渲染。
    """

    TAGS_CHANGED = Signal(list)  # 标签集合发生增删变更时广播（携带当前完整的标签字符串列表）

    def __init__(
            self,
            tags: list[str] | None = None,
            placeholder: str = TagInputBoxText.PLACEHOLDER_NORMAL,
            parent: QWidget | None = None,
    ) -> None:
        """
        初始化流式标签输入容器。

        :param tags: 初始载入的标签列表（可选）
        :param placeholder: 容器无标签时的默认提示占位文案
        :param parent: 父级 Qt 控件指针
        """
        super().__init__(parent=parent)

        # ---------------- 数据与状态配置 ----------------

        self._tags: list[str] = []  # 内部维护的已生效标签列表
        self._placeholder: str = placeholder  # 原始空状态占位提示

        # ---------------- 基础控件属性 ----------------

        self.setObjectName("TagInputBox")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        # ---------------- 初始化生命周期 ----------------

        self._init_ui()  # 1. 构建各子控件并装配布局
        self._apply_style()  # 2. 计算并渲染容器及输入框样式
        self._init_connections()  # 3. 挂载用户交互信号槽

        # ---------------- 数据回显 ----------------

        if tags:
            self.set_tags(tags)

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        构建控件骨架并装配流式布局。
        """
        self.setMinimumHeight(46)  # 保持最小高度
        self.setMaximumHeight(100)  # 限制最大高度，防止行数过多引发弹窗布局死锁卡顿

        # -------------------- 1. 外层容器与流式布局 --------------------

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)  # 留白适度，防止标签贴附外边框
        root_layout.setSpacing(0)

        self.scroll_area = SingleDirectionScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.enableTransparentBackground()
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.flow_container = QWidget(self.scroll_area)  # 核心流式排布容器
        self.flow_container.setStyleSheet("background: transparent;")
        self.flow_layout = FlowLayout(self.flow_container, needAni=False)
        self.flow_layout.setContentsMargins(6, 6, 6, 6)
        self.flow_layout.setSpacing(6)  # 胶囊与胶囊、胶囊与输入框之间的间距

        # -------------------- 2. 尾部内嵌轻量输入框 --------------------

        self.input_edit = QLineEdit(self.flow_container)
        self.input_edit.setPlaceholderText(self._placeholder)
        self.input_edit.setFixedHeight(28)  # 输入框高度提升为 28px
        self.input_edit.setMinimumWidth(80)  # 最小宽度调整为 80px，留出更多给胶囊折行空间
        self.input_edit.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                font-size: 13px;
                padding-left: 4px;
            }
        """)

        self.flow_layout.addWidget(self.input_edit)  # 挂载至流式布局末端
        self.scroll_area.setWidget(self.flow_container)  # 挂载流式容器到滚动视口
        root_layout.addWidget(self.scroll_area)  # 装配滚动区域

    # ============================== 样式渲染 ==============================

    def _apply_style(self) -> None:
        """
        根据当前深/浅色模式动态渲染容器边框与文字颜色。
        """
        dark = isDarkTheme()
        bg_color = "rgba(255, 255, 255, 0.06)" if dark else "rgba(255, 255, 255, 0.70)"
        border_color = "rgba(255, 255, 255, 0.12)" if dark else "rgba(0, 0, 0, 0.15)"
        text_color = "#FFFFFF" if dark else "#000000"

        self.setStyleSheet(f"""
            QWidget#TagInputBox {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 6px;
            }}
            QLineEdit {{
                color: {text_color};
            }}
        """)

    # ============================== 事件与信号槽 ==============================

    def _init_connections(self) -> None:
        """
        挂载事件过滤器与全局主题切换。
        """
        self.input_edit.installEventFilter(self)  # 安全安装事件过滤器接管键盘按键
        qconfig.themeChanged.connect(self._apply_style)  # 全局主题变更联动

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """
        事件过滤器：精准拦截内联输入框的键盘按键动作。

        :param obj: 触发事件的目标对象指针
        :param event: 发生的具体事件对象指针
        :return: 如果事件被成功拦截处理则返回 True，否则返回 False
        """
        if obj == self.input_edit and event.type() == QEvent.Type.KeyPress:
            if isinstance(event, QKeyEvent) and self._handle_input_key_press(event):
                return True
        return super().eventFilter(obj, event)

    def _handle_input_key_press(self, event: QKeyEvent) -> bool:
        """
        处理内联输入框键盘按键逻辑。

        提供回车/逗号直接提交生成徽章、空内容退格键就地删除尾部标签的连贯手感。

        :param event: 键盘按键事件对象指针
        :return: 是否成功处理并拦截该事件
        """
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Comma):  # 回车或逗号触发提交生成标签
            self._commit_current_input()
            return True

        if event.key() == Qt.Key.Key_Backspace and not self.input_edit.text() and self._tags:  # 空文本时按退格键就地移除最后一个标签
            self.remove_tag(self._tags[-1])
            return True

        return False

    # ============================== 业务操作接口 ==============================

    def _commit_current_input(self) -> None:
        """
        将当前输入框内的非空字符转换为标签微徽章。
        """
        text = self.input_edit.text().strip().replace(",", "")
        if text:
            self.add_tag(text)
            self.input_edit.clear()

    def add_tag(self, tag: str) -> None:
        """
        向容器中追加新标签微徽章。

        自动执行首尾空格去除与去重检测；成功追加后重设占位文案并向外广播变更信号。

        :param tag: 待添加的标签字符串
        """
        clean_tag = tag.strip()
        if not clean_tag or clean_tag in self._tags:
            return

        self._tags.append(clean_tag)
        badge = TagBadge(
            text=clean_tag,
            removable=True,
            on_remove=self.remove_tag,
            parent=self.flow_container,
        )

        idx = self.flow_layout.indexOf(self.input_edit)  # 保证输入框始终位于流式布局的最末端
        self.flow_layout.insertWidget(idx, badge)

        self._update_placeholder()
        self.TAGS_CHANGED.emit(self.get_tags())

    def remove_tag(self, tag: str) -> None:
        """
        从容器中移除指定标签微徽章。

        同时安全从布局中摘除并销毁对应的 Qt 控件对象，并向外广播变更信号。

        :param tag: 待移除的标签文本
        """
        if tag not in self._tags:
            return

        self._tags.remove(tag)

        for i in reversed(range(self.flow_layout.count())):  # 反向遍历安全摘除并销毁对应的 TagBadge 实例
            item = self.flow_layout.itemAt(i)
            if item and item.widget():
                widget = item.widget()
                if isinstance(widget, TagBadge) and widget.tag_text == tag:
                    self.flow_layout.takeAt(i)
                    widget.hide()
                    widget.deleteLater()
                    break

        self._update_placeholder()
        self.TAGS_CHANGED.emit(self.get_tags())

    def set_tags(self, tags: list[str]) -> None:
        """
        全量覆盖重置当前标签列表。

        :param tags: 待灌入的新标签字符串列表
        """
        self.clear()
        for t in tags:
            self.add_tag(t)

    def get_tags(self) -> list[str]:
        """
        获取当前容器内所有已生效的标签列表副本。

        :return: 标签文本字符串列表
        """
        return list(self._tags)

    def clear(self) -> None:
        """
        清空容器内所有标签徽章与输入框文字。
        """
        self._tags.clear()
        self.input_edit.clear()

        for i in reversed(range(self.flow_layout.count())):  # 销毁除输入框外的所有 TagBadge 实例
            item = self.flow_layout.itemAt(i)
            if item and item.widget():
                widget = item.widget()
                if isinstance(widget, TagBadge):
                    self.flow_layout.takeAt(i)
                    widget.hide()
                    widget.deleteLater()

        self._update_placeholder()
        self.TAGS_CHANGED.emit([])

    def _update_placeholder(self) -> None:
        """
        根据当前是否已有标签动态调整占位文案宽度。
        """
        if self._tags:
            self.input_edit.setPlaceholderText(TagInputBoxText.PLACEHOLDER_COMPACT)
        else:
            self.input_edit.setPlaceholderText(self._placeholder)
