from collections.abc import Sequence

from PySide6.QtCore import (
    Property, QEasingCurve, QEvent, QObject, QParallelAnimationGroup, QPropertyAnimation, QTimer, Qt,
)
from PySide6.QtGui import (
    QColor, QLinearGradient, QPainter, QPen,
)
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    CaptionLabel, CardWidget, themeColor, isDarkTheme, qconfig,
)

from app.constants import MultiStageProgressCardText


class MultiStageProgressCard(CardWidget):
    """
    多阶段通用呼吸流光进度卡片组件。

    集成阶段流转芯片指示器、宏观批次总进度轨道、微观单项细节进度轨道（支持不确定流光与定量填充）以及动态状态文案。
    """

    def __init__(self, stages: Sequence[str] = (), parent: QWidget | None = None) -> None:
        """
        初始化多阶段进度卡片。

        :param stages: 初始阶段名称序列，默认为空
        :param parent: 父级 Qt 控件，默认为 None
        """
        super().__init__(parent=parent)

        # -------------------- 任务状态 --------------------

        self._stages: list[str] = list(stages)
        self._current_stage_idx: int = 0
        self._is_failed: bool = False

        # -------------------- 进度状态 --------------------

        self._batch_val: float = 0.0  # -1 表示未知，使用流光动画；0~100 表示明确的定量进度
        self._detail_val: float = -1.0

        # -------------------- 更新缓存 --------------------

        self._cached_desc: str = ""  # 缓存上一次渲染内容，降低高频回调下的重复重绘开销
        self._cached_detail_pct: int = -999
        self._cached_batch_curr: int = -1

        # -------------------- 动画与定时器状态 --------------------

        self._phase: float = 0.0
        self._breath_alpha: float = 0.5

        self._hide_timer = QTimer(self)  # 任务完成/失败后的自动隐藏定时器
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(lambda: self.setVisible(False))

        self._init_animations()
        self._init_ui()
        self._init_theme_listener()
        self._init_lifecycle_listener()  # 统一生命周期管理

        self.setVisible(False)  # 初始化完成后默认隐藏，由 start_task() 触发显示

    # ============================== 呼吸动画驱动属性 ==============================

    @Property(float)
    def phase(self) -> float:
        """
        获取流光动画当前位置。

        :return: 当前流光位置
        """
        return self._phase

    @phase.setter
    def phase(self, val: float) -> None:
        """
        设置流光动画当前位置。

        :param val: 当前流光位置
        """
        self._phase = val
        if self._detail_val < 0 and self.isVisible():  # 仅在不可确定进度状态且卡片可见时触发重绘流光
            self._bar_detail.update()

    @Property(float)
    def breath_alpha(self) -> float:
        """
        获取进度条呼吸透明度。

        :return: 当前呼吸透明度系数
        """
        return self._breath_alpha

    @breath_alpha.setter
    def breath_alpha(self, val: float) -> None:
        """
        设置进度条呼吸透明度。

        :param val: 当前呼吸透明度系数
        """
        self._breath_alpha = val
        if self.isVisible():  # 两条进度轨道共用呼吸透明度动画
            self._bar_batch.update()
            self._bar_detail.update()

    # ============================== 内部初始化模块（分类封装） ==============================

    def _init_animations(self) -> None:
        """
        初始化流光扫描与透明度呼吸动画。

        流光动画控制不确定进度状态下的横向扫描位置；呼吸动画控制进度条强调色的透明度变化。
        """
        self._anim_group = QParallelAnimationGroup(self)

        # -------------------- 流光扫描动画 --------------------

        sweep = QPropertyAnimation(self, b"phase", self)
        sweep.setDuration(2000)
        sweep.setStartValue(-0.3)
        sweep.setEndValue(1.3)
        sweep.setLoopCount(-1)
        sweep.setEasingCurve(QEasingCurve.Type.InOutSine)

        # -------------------- 呼吸透明度动画 --------------------

        breath = QPropertyAnimation(self, b"breath_alpha", self)
        breath.setDuration(1600)
        breath.setStartValue(0.4)
        breath.setKeyValueAt(0.5, 1.0)
        breath.setEndValue(0.4)
        breath.setLoopCount(-1)
        breath.setEasingCurve(QEasingCurve.Type.SineCurve)

        self._anim_group.addAnimation(sweep)
        self._anim_group.addAnimation(breath)

    def _init_theme_listener(self) -> None:
        """
        初始化全局主题变更监听。

        主题切换后需要重新绘制阶段标签和进度轨道，因此由进度卡片直接监听 QFluentWidgets 的主题信号。
        """
        try:
            qconfig.themeChanged.connect(self._on_global_theme_changed)
        except AttributeError:
            pass

    def _init_lifecycle_listener(self) -> None:
        """
        通过 destroyed 信号统一托管组件销毁时的资源清理。
        """
        self.destroyed.connect(self._cleanup_resources)

    def _init_ui(self) -> None:
        """
        初始化进度卡片界面。

        界面依次包含阶段标签、总体进度、当前细节进度和状态描述。
        """
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(18, 16, 18, 16)
        self.main_layout.setSpacing(14)

        # -------------------- 1. 顶部阶段流转芯片指示器布局 --------------------

        self._chips_layout = QHBoxLayout()
        self._chips_layout.setSpacing(6)

        self._chip_labels: list[CaptionLabel] = []
        self._arrow_labels: list[CaptionLabel] = []

        if self._stages:
            self._rebuild_chips()
        self.main_layout.addLayout(self._chips_layout)

        # -------------------- 2. 宏观总体进度轨道行 --------------------

        (
            self._batch_container,
            self._bar_batch,
            self._lbl_batch_stat,
        ) = self._create_progress_row(
            title_text=MultiStageProgressCardText.LABEL_BATCH_TITLE,
            stat_initial_text=MultiStageProgressCardText.BATCH_STAT_FORMAT.format(current=0, total=0),
            stat_fixed_width=70,
        )
        self.main_layout.addWidget(self._batch_container)

        # -------------------- 3. 微观单项细节进度轨道行 --------------------

        (
            self._detail_container,
            self._bar_detail,
            self._lbl_detail_pct,
        ) = self._create_progress_row(
            title_text=MultiStageProgressCardText.LABEL_DETAIL_TITLE,
            stat_initial_text=MultiStageProgressCardText.PLACEHOLDER_PCT,
            stat_fixed_width=40,
        )
        self.main_layout.addWidget(self._detail_container)

        # -------------------- 4. 底部动态状态文案标签 --------------------

        self._desc_scroll = QScrollArea(self)
        self._desc_scroll.setWidgetResizable(False)  # 关闭自适应缩放，交由标签自身宽度驱动横向滚动条
        self._desc_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._desc_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._desc_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._desc_scroll.setFixedHeight(34)  # 预留单行文案 + 底部横向滚动条高度，避免贴边裁切
        self._desc_scroll.setMinimumWidth(0)
        self._desc_scroll.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)  # 阻止长文案反向撑宽卡片
        self._desc_scroll.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._desc_scroll.viewport().setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._desc_scroll.viewport().setStyleSheet("background: transparent;")  # 避免半透明/图片主题下出现底色块

        self._lbl_desc = CaptionLabel(self._desc_scroll)  # 传入父控件规避 qfluentwidgets 类型存根误报
        self._lbl_desc.setText(MultiStageProgressCardText.STATUS_READY)
        self._lbl_desc.setFixedHeight(20)
        self._lbl_desc.adjustSize()  # 同步初始文本宽度，确保滚动视口范围准确
        self._lbl_desc.setToolTip(MultiStageProgressCardText.STATUS_READY)
        self._desc_scroll.setWidget(self._lbl_desc)
        self.main_layout.addWidget(self._desc_scroll)

    # ============================== 内部辅助与回调逻辑 ==============================

    def _cleanup_resources(self) -> None:
        """
        组件销毁时安全停止动画组与定时器，防止后台无谓刷新。
        """
        try:
            self._anim_group.stop()
            self._hide_timer.stop()
        except (RuntimeError, AttributeError):
            pass

    def _on_global_theme_changed(self) -> None:
        """
        响应全局主题变更，重新刷新芯片标签与自绘轨道。

        主题变化后重新刷新阶段标签和两条自绘进度轨道。
        """
        self._refresh_chip_styles()
        self._bar_batch.update()
        self._bar_detail.update()

    def _rebuild_chips(self) -> None:
        """
        根据当前阶段列表重新构建阶段标签。

        每次启动新任务时，阶段名称可能发生变化，因此需要清理原有标签后重新创建。
        """
        while self._chips_layout.count():  # 清理旧阶段标签及阶段之间的箭头
            item = self._chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._chip_labels.clear()
        self._arrow_labels.clear()

        for i, name in enumerate(self._stages):
            lbl = CaptionLabel(f" {i + 1}. {name} ", self)
            lbl.setFixedHeight(22)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setMaximumWidth(160)
            lbl.setToolTip(name)  # 增加悬停提示，避免长文本在窄屏下省略后无法查看完整阶段

            self._chip_labels.append(lbl)
            self._chips_layout.addWidget(lbl)

            if i < len(self._stages) - 1:  # 最后一个阶段后不再添加阶段分隔箭头
                arrow = CaptionLabel("›", self)
                arrow.setStyleSheet("color: rgba(128, 128, 128, 0.4); font-size: 14px;")
                self._arrow_labels.append(arrow)
                self._chips_layout.addWidget(arrow)

        self._chips_layout.addStretch(1)  # 将剩余空间放在阶段标签右侧，避免标签被布局强制拉伸
        self._refresh_chip_styles()

    def _create_progress_row(
            self,
            title_text: str,
            stat_initial_text: str,
            stat_fixed_width: int,
    ) -> tuple[QWidget, QWidget, CaptionLabel]:
        """
        创建标准进度条水平行，消除批次进度与细节进度之间的重复样板代码。

        :param title_text: 左侧前缀标题文本
        :param stat_initial_text: 右侧状态标签初始文本
        :param stat_fixed_width: 右侧状态标签固定宽度
        :return: (行容器组件, 进度自绘条载体组件, 右侧数值标签组件)
        """
        container = QWidget(self)
        row_layout = QHBoxLayout(container)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(12)

        lbl_title = CaptionLabel(title_text, container)
        lbl_title.setFixedWidth(60)
        row_layout.addWidget(lbl_title)

        bar = QWidget(container)
        bar.setFixedHeight(6)
        bar.installEventFilter(self)
        row_layout.addWidget(bar, 1)

        lbl_stat = CaptionLabel(stat_initial_text, container)
        lbl_stat.setFixedWidth(stat_fixed_width)
        lbl_stat.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row_layout.addWidget(lbl_stat)

        return container, bar, lbl_stat

    def _refresh_chip_styles(self) -> None:
        """
        根据当前阶段、任务状态和主题刷新阶段标签样式。

        当前阶段使用主题强调色突出显示；已完成阶段降低显示强度；待执行阶段进一步弱化；任务异常时当前阶段切换为红色警告样式。
        """
        dark = isDarkTheme()
        accent_hex = themeColor().name()

        for i, lbl in enumerate(self._chip_labels):

            # -------------------- 当前阶段 --------------------

            if i == self._current_stage_idx:
                if self._is_failed:
                    lbl.setStyleSheet(
                        "border-radius: 4px; background: rgba(232, 17, 35, 0.25); "
                        "color: #ff4d4f; font-weight: bold;"
                    )
                else:
                    bg = f"{accent_hex}40" if dark else f"{accent_hex}25"
                    lbl.setStyleSheet(
                        f"border-radius: 4px; background: {bg}; "
                        f"color: {accent_hex}; font-weight: bold;"
                    )

            # -------------------- 已完成阶段 --------------------

            elif i < self._current_stage_idx:
                color = "rgba(255, 255, 255, 0.5)" if dark else "rgba(0, 0, 0, 0.45)"
                lbl.setStyleSheet(f"border-radius: 4px; background: transparent; color: {color};")

            # -------------------- 待执行阶段 --------------------

            else:
                color = "rgba(255, 255, 255, 0.25)" if dark else "rgba(0, 0, 0, 0.2)"
                lbl.setStyleSheet(f"border-radius: 4px; background: transparent; color: {color};")

        for arrow in self._arrow_labels:  # 阶段箭头只承担视觉分隔作用，不随任务阶段改变
            color = "rgba(255, 255, 255, 0.2)" if dark else "rgba(0, 0, 0, 0.15)"
            arrow.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 14px;")

    # ============================== 轨道自绘与事件分发 ==============================

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """
        处理进度轨道的绘制事件。

        两条进度轨道均使用普通 QWidget 作为绘制载体，在 Paint 事件中根据当前进度状态执行统一的自绘逻辑。

        :param watched: 产生事件的 Qt 对象
        :param event: 当前 Qt 事件
        :return: 是否已经处理当前事件
        """
        if event.type() == QEvent.Type.Paint:
            if watched is self._bar_batch:
                self._render_bar_track(self._bar_batch, self._batch_val)
                return True
            elif watched is self._bar_detail:
                self._render_bar_track(self._bar_detail, self._detail_val)
                return True
        return super().eventFilter(watched, event)

    def _render_bar_track(self, target: QWidget, value: float) -> None:
        """
        绘制单条进度轨道（支持不确定流光与定量填充）。

        :param target: 当前需要绘制的进度条控件
        :param value: 当前进度值；-1 表示流光状态，0~100 表示定量进度
        """
        painter = QPainter(target)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = target.width(), target.height()
        radius = h / 2
        dark = isDarkTheme()
        accent = QColor("#FF4D4F") if self._is_failed else themeColor()

        # -------------------- 绘制背景轨道 --------------------

        track_color = QColor(255, 255, 255, 24) if dark else QColor(0, 0, 0, 16)
        painter.setPen(QPen(QColor(255, 255, 255, 12) if dark else QColor(0, 0, 0, 10), 1))
        painter.setBrush(track_color)
        painter.drawRoundedRect(1, 1, w - 2, h - 2, radius - 1, radius - 1)
        painter.setPen(Qt.PenStyle.NoPen)

        # -------------------- 不确定进度：流光状态 --------------------

        if value < 0 and not self._is_failed:
            center_x = w * self._phase
            grad = QLinearGradient(center_x - 140, 0, center_x + 140, 0)
            c_edge = QColor(accent)
            c_edge.setAlpha(0)
            c_core = QColor(accent)
            c_core.setAlpha(int(255 * self._breath_alpha))

            grad.setColorAt(0.0, c_edge)
            grad.setColorAt(0.5, c_core)
            grad.setColorAt(1.0, c_edge)
            painter.setBrush(grad)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, radius - 1, radius - 1)

        # -------------------- 确定进度：定量填充 --------------------

        else:
            fill_w = max(0.0, (w - 2) * (min(100.0, max(0.0, value)) / 100.0))
            if fill_w > 0:
                c = QColor(accent)
                c.setAlpha(int(255 * (0.8 if self._is_failed else self._breath_alpha)))
                painter.setBrush(c)
                painter.drawRoundedRect(1, 1, int(fill_w), h - 2, radius - 1, radius - 1)

        painter.end()  # 显式终结 Painter，避免设备占用及潜在告警

    # ============================== 外部调用接口 ==============================

    def start_task(self, stages: Sequence[str], batch_total: int = 1) -> None:
        """
        启动新的进度任务。

        :param stages: 当前任务阶段名称序列
        :param batch_total: 当前批次任务总数量，默认为 1
        """
        self._hide_timer.stop()  # 确保新任务启动时清除旧的隐藏定时器

        self._stages = list(stages)
        self._is_failed = False
        self._rebuild_chips()

        self._current_stage_idx = 0  # 先重置当前阶段，再重建阶段标签，避免新任务短暂继承上一任务的阶段高亮状态
        self._refresh_chip_styles()

        self._batch_container.setVisible(batch_total > 1)  # 初始化时默认隐藏批次轨道，待 Worker 扫描出确切数目后再控制显隐

        # -------------------- 重置进度状态 --------------------

        self._batch_val = 0.0
        self._detail_val = -1.0

        self._cached_desc = ""
        self._cached_detail_pct = -999
        self._cached_batch_curr = -1

        # -------------------- 重置显示状态 --------------------

        self._lbl_batch_stat.setText(
            MultiStageProgressCardText.BATCH_STAT_FORMAT.format(
                current=0, total=batch_total,
            )
        )
        self._lbl_detail_pct.setText(MultiStageProgressCardText.PLACEHOLDER_PCT)
        self._set_desc_text(MultiStageProgressCardText.STATUS_INITIALIZING)

        self._anim_group.start()  # 每次启动任务均重新启动动画周期
        self.setVisible(True)

    def set_batch_total(self, total: int) -> None:
        """
        动态设置或更正当前批次归档的总数量。

        当扫描结束识别出具体的归档总数后调用。若数量大于 1，则动态激活并显示总体进度条。

        :param total: 扫描后确定的实际批次归档总数
        """
        self._cached_batch_curr = -1
        self._lbl_batch_stat.setText(
            MultiStageProgressCardText.BATCH_STAT_FORMAT.format(
                current=0, total=total,
            )
        )
        self._batch_container.setVisible(total > 1)

    def update_progress(
            self,
            stage_idx: int,
            desc: str,
            detail_pct: int = -1,
            batch_curr: int = 1,
            batch_total: int = 1,
    ) -> None:
        """
        更新当前任务进度。

        内置状态缓存，仅在实际内容发生变化时刷新对应控件，从而降低高频任务回调带来的 GUI 重绘开销。

        :param stage_idx: 当前阶段序号，从 0 开始
        :param desc: 当前任务状态描述
        :param detail_pct: 当前阶段进度；-1 表示不确定进度
        :param batch_curr: 当前已完成的批次任务数量
        :param batch_total: 当前批次任务总数量
        """
        if self._is_failed:  # Fail 状态下忽略可能延迟到达的后台进度信号
            return

        # -------------------- 当前阶段 --------------------

        if stage_idx != self._current_stage_idx:
            self._current_stage_idx = stage_idx
            self._refresh_chip_styles()

        # -------------------- 状态描述 --------------------

        if desc != self._cached_desc:
            self._cached_desc = desc
            self._set_desc_text(desc)

        # -------------------- 当前步骤进度 --------------------

        if detail_pct != self._cached_detail_pct:
            self._cached_detail_pct = detail_pct
            self._detail_val = detail_pct
            self._lbl_detail_pct.setText(
                MultiStageProgressCardText.DETAIL_PCT_FORMAT.format(
                    percent=detail_pct
                )
                if detail_pct >= 0
                else MultiStageProgressCardText.PLACEHOLDER_PCT
            )
            self._bar_detail.update()

        # -------------------- 总体批次进度 --------------------

        if batch_total > 1 and batch_curr != self._cached_batch_curr:
            self._cached_batch_curr = batch_curr
            self._batch_val = (batch_curr / batch_total) * 100.0
            self._lbl_batch_stat.setText(
                MultiStageProgressCardText.BATCH_STAT_FORMAT.format(
                    current=batch_curr, total=batch_total,
                )
            )
            self._bar_batch.update()

    def finish_task(self, summary_text: str = MultiStageProgressCardText.STATUS_ALL_FINISHED) -> None:
        """
        将当前任务切换为完成状态，并在展示 4 秒后自动隐藏卡片。

        :param summary_text: 任务完成后的总结提示文本
        """
        self._is_failed = False
        self._current_stage_idx = len(self._stages) - 1
        self._refresh_chip_styles()
        self._set_desc_text(summary_text)

        self._batch_val = 100.0  # 完成后两条进度轨道均固定为 100%，同时停止动画，使界面进入稳定状态
        self._detail_val = 100.0
        self._lbl_detail_pct.setText(
            MultiStageProgressCardText.DETAIL_PCT_FORMAT.format(percent=100)
        )

        self._anim_group.stop()
        self._bar_batch.update()
        self._bar_detail.update()

        self._hide_timer.start(4000)  # 任务完成后延时 4 秒自动隐藏卡片

    def fail_task(self, error_msg: str = MultiStageProgressCardText.DEFAULT_FAIL_MSG) -> None:
        """
        将当前任务切换为异常中止状态（异常时常驻展示，不自动隐藏）。

        :param error_msg: 异常或中止原因描述
        """
        self._is_failed = True  # 异常状态停止动画并切换红色视觉状态，防止界面继续表现为任务正常运行
        self._refresh_chip_styles()

        error_text = MultiStageProgressCardText.STATUS_FAILED_PREFIX.format(error=error_msg)
        self._set_desc_text(error_text)  # 同步文案、悬停提示与滚动视口宽度
        self._lbl_detail_pct.setText(MultiStageProgressCardText.STATUS_ERROR_PCT)

        self._anim_group.stop()
        self._bar_batch.update()
        self._bar_detail.update()

    def cancel_task(self, message: str = "任务已取消") -> None:
        """
        显示独立的取消完成状态，不使用错误颜色或错误码。

        :param message: 取消状态描述文本
        """
        self._is_failed = False  # 取消属于主动终止，不走错误芯片与错误码样式
        self._refresh_chip_styles()

        self._set_desc_text(message)
        self._lbl_detail_pct.setText(MultiStageProgressCardText.STATUS_CANCELED_PCT)

        self._anim_group.stop()
        self._bar_batch.update()
        self._bar_detail.update()

    def _set_desc_text(self, text: str) -> None:
        """
        更新状态描述并同步标签尺寸，避免长文本只显示旧宽度的一小段。

        :param text: 待展示的状态描述文本
        """
        self._lbl_desc.setText(text)
        self._lbl_desc.setToolTip(text)  # 保持悬停提示与当前完整描述一致
        self._lbl_desc.adjustSize()  # 主动重算宽度，驱动 QScrollArea 横向滚动条按需出现
