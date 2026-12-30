from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from qfluentwidgets import (
    FluentIconBase, LineEdit, PushSettingCard, SettingCard, SettingCardGroup, SwitchSettingCard,
)


class BaseSettingGroup(SettingCardGroup):
    """
    设置卡片组抽象基类。

    统一规范设置组的标准生命周期流转（卡片构建 -> 状态回显 -> 信号槽绑定），并封装右侧操作区域的装配挂载逻辑，消除样板代码重复。
    """

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        """
        初始化设置卡片组基类。

        :param title: 设置卡片组分组标题
        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(title, parent=parent)

        self._init_cards()  # 1. 构建各设置卡片并装配
        self._load_cached_state()  # 2. 从持久化配置中回显状态（先于事件绑定，避免首次加载误触写盘）
        self._init_connections()  # 3. 挂载用户交互信号槽

    # ============================== 生命周期模板方法 ==============================

    def _init_cards(self) -> None:
        """
        构建设置卡片并装配至当前组，由子类覆写实现。
        """
        pass

    def _load_cached_state(self) -> None:
        """
        从持久化配置中读取并恢复控件显示状态，由子类按需覆写实现。
        """
        pass

    def _init_connections(self) -> None:
        """
        绑定各卡片控件的交互信号槽，由子类按需覆写实现。
        """
        pass

    # ============================== 辅助装配方法 ==============================

    def setup_card_action(self, card: SettingCard, action_widget: QWidget) -> None:
        """
        统一装配设置卡片右侧操作区域并挂载至当前卡片组。

        :param card: 承载业务的设置卡片实例
        :param action_widget: 放置于右侧操作区域的交互组件（如 ComboBox、SpinBox、ColorPicker 等）
        """
        card.hBoxLayout.addWidget(action_widget, 0, Qt.AlignmentFlag.AlignRight)
        card.hBoxLayout.addSpacing(16)
        self.addSettingCard(card)

    def add_switch_card(
            self,
            icon: FluentIconBase,
            title: str,
            content: str = "",
    ) -> SwitchSettingCard:
        """
        快捷构建并装配开关卡片（SwitchSettingCard），支持可选直连状态切换回调。

        :param icon: Fluent 风格图标
        :param title: 卡片主标题
        :param content: 卡片副标题/描述说明
        :return: 实例化并已添加至布局的 SwitchSettingCard 对象
        """
        card = SwitchSettingCard(icon, title, content, parent=self)
        self.addSettingCard(card)

        return card

    def add_push_card(
            self,
            btn_text: str,
            icon: FluentIconBase,
            title: str,
            content: str = "",
    ) -> PushSettingCard:
        """
        快捷构建并装配按钮卡片（PushSettingCard），支持可选直连点击回调。

        :param btn_text: 触发按钮文字
        :param icon: Fluent 风格图标
        :param title: 卡片主标题
        :param content: 卡片副标题/描述说明
        :return: 实例化并已添加至布局的 PushSettingCard 对象
        """
        card = PushSettingCard(btn_text, icon, title, content, parent=self)
        self.addSettingCard(card)

        return card

    def add_line_edit_card(
            self,
            icon: FluentIconBase,
            title: str,
            content: str = "",
            placeholder: str = "",
            fixed_width: int = 150,
    ) -> tuple[SettingCard, LineEdit]:
        """
        快捷构建右侧包含单行输入框的设置卡片。

        :param icon: Fluent 风格图标
        :param title: 卡片主标题
        :param content: 卡片副标题/描述说明
        :param placeholder: 输入框占位提示文本
        :param fixed_width: 输入框固定显示宽度
        :return: (卡片实例, 单行输入框实例) 元组
        """
        card = SettingCard(icon, title, content, parent=self)
        line_edit = LineEdit(card)
        line_edit.setPlaceholderText(placeholder)
        line_edit.setClearButtonEnabled(True)
        line_edit.setFixedWidth(fixed_width)

        self.setup_card_action(card, line_edit)
        return card, line_edit
