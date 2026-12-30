from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)
from qfluentwidgets import (
    CardWidget, FluentIcon as FIF, InfoBar, InfoBarPosition, SegmentedWidget, TitleLabel,
)

from app.components import ArchiveOptionsCard, MultiStageProgressCard, PathListCard
from app.constants import ArchiveViewText
from app.workers import (
    ArchiveBaseWorker, ArchiveCompressParams, ArchiveCompressWorker, ArchiveExtractParams, ArchiveExtractWorker,
)
from common import config, logger
from engines.archive import ArchiveResult


@dataclass(slots=True)
class ArchiveTaskEntry:
    """
    在界面提交时固化的单项归档任务。

    统一承载任务标识、归档模式、参数快照、执行引擎及运行态字段，供队列调度与状态回显使用。
    """

    task_id: int  # 任务唯一序号
    mode: Literal["extract", "compress"]  # 归档操作模式：解压或压缩
    params: ArchiveExtractParams | ArchiveCompressParams  # 提交时固化的参数对象
    engine_name: Literal["bz", "7z"]  # 选定的归档引擎标识
    title: str  # 界面展示用任务标题
    state: Literal["queued", "running", "canceling"] = "queued"  # 当前调度状态
    error: str = ""  # 失败或异常时的错误信息
    results: list[ArchiveResult] | None = None  # 归档执行结果列表
    cancel_requested: bool = False  # 是否已收到用户取消请求


class ArchiveView(QWidget):
    """
    归档处理工作台主视图（采用左侧固定全宽工作区 + 右侧外部吸附浮动日志控制台窗口布局）。

    采用卡片式架构组装：
        1. PathListCard: 动态源目标路径列表管理与批量录入（已内聚智能拖拽与定向替换逻辑）；
        2. ArchiveOptionsCard: 输出目录、密码、常规控制与参数配置；
        3. MultiStageProgressCard: 具备呼吸流光与物理落盘监控的多阶段进度卡片；
    """

    PROGRESS_AUTO_HIDE_MS: int = 5000  # 进度条完成后统一延迟隐藏时间（毫秒）

    def __init__(self, parent: QWidget | None = None) -> None:
        """
        初始化归档主视图。

        :param parent: 父级 Qt 控件指针，默认为 None
        """
        super().__init__(parent=parent)

        self.setObjectName("ArchiveView")  # 设置对象名称，便于 Qt 样式表或调试时进行识别

        self._init_state()
        self._init_timers()
        self._init_lifecycle_listener()

        self._init_ui()
        self._load_cached_state()  # 状态恢复先于事件绑定，避免首次渲染触发写盘
        self._init_events()

    def _init_state(self) -> None:
        """
        初始化内部核心状态与平滑进度过渡变量。
        """
        self.worker: ArchiveBaseWorker | None = None  # 当前正在执行的后台归档任务（解压或压缩）；空闲时为 None
        self._current_mode: str = "extract"  # 显式保存当前工作模式

        self._task_entries: list[ArchiveTaskEntry] = []  # 按提交顺序排列的运行与等待任务
        self._active_task_id: int | None = None
        self._next_task_id: int = 1

        self._target_stage_idx: int = 0  # 平滑进度过渡状态变量
        self._target_desc: str = ""
        self._target_detail_pct: int = -1
        self._target_batch_curr: int = 1
        self._target_batch_total: int = 1

        self._display_detail_pct: float = -1.0  # 用于 UI 平滑过渡的浮点进度

    def _init_timers(self) -> None:
        """
        初始化界面定时器（平滑进度刷新定时器与自动隐藏定时器）。
        """
        self._smooth_timer = QTimer(self)  # UI 刷新高频驱动定时器（每 30ms 平滑逼近目标进度，消除跳跃感）
        self._smooth_timer.setInterval(30)
        self._smooth_timer.timeout.connect(self._on_update_smooth_progress)

        self._cleanup_timer = QTimer(self)  # 进度隐藏可控定时器，避免多次任务触发竞态重叠
        self._cleanup_timer.setSingleShot(True)
        self._cleanup_timer.timeout.connect(self._on_progress_cleanup)

    def _init_lifecycle_listener(self) -> None:
        """
        通过 destroyed 信号统一托管组件销毁时的资源清理。
        """
        self.destroyed.connect(self._cleanup_resources)

    # ============================== UI 构建 ==============================

    def _init_ui(self) -> None:
        """
        初始化单栏主视图布局：归档工作台独占整个页面，宽度舒适、绝对不被挤压。
        """
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.main_layout.setSpacing(0)
        self.main_layout.setContentsMargins(36, 28, 36, 28)

        # -------------------- 可滚动工作区 --------------------

        self.content_scroll = QScrollArea(self)
        self.content_scroll.setObjectName("ArchiveContentScroll")
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.content_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.content_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.content_scroll.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.content_scroll.viewport().setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.content_scroll.viewport().setStyleSheet("background: transparent;")

        self.left_container = QWidget(self.content_scroll)
        self.left_container.setObjectName("ArchiveContentContainer")
        self.left_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        left_layout = QVBoxLayout(self.left_container)
        left_layout.setSpacing(16)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetNoConstraint)  # 允许布局内部自由伸缩，禁止子项把顶层窗口撑大

        self._init_header(left_layout)  # 1. 顶部标题与分段控制
        self._init_work_card(left_layout)  # 2. 核心操作大卡片
        self._init_progress_bar(left_layout)  # 3. 多阶段动态进度监控卡片
        self._init_task_queue(left_layout)  # 4. 当前任务与等待队列
        left_layout.addStretch(1)  # 底部留白弹簧

        self.content_scroll.setWidget(self.left_container)
        self.main_layout.addWidget(self.content_scroll, 1)

    def _init_header(self, layout: QVBoxLayout) -> None:
        """
        初始化顶部标题栏，将分段控件与外部日志面板切换按钮稳定锁定在右侧。

        :param layout: 主视图的垂直布局
        """
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        title_lbl = TitleLabel(ArchiveViewText.PAGE_TITLE, self)
        header_layout.addWidget(title_lbl)

        header_layout.addStretch(1)  # 弹簧吸收中间空白，使模式切换器保持在右侧

        self.segment = SegmentedWidget(self)
        self.segment.setSizePolicy(
            QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed
        )  # 限制分段控件尺寸，避免窗口拉伸时按钮跟随变形
        self.segment.addItem("extract", ArchiveViewText.TAB_EXTRACT, icon=cast(str, cast(object, FIF.FOLDER_ADD)))
        self.segment.addItem("compress", ArchiveViewText.TAB_COMPRESS, icon=cast(str, cast(object, FIF.ZIP_FOLDER)))
        header_layout.addWidget(self.segment)

        layout.addLayout(header_layout)

    def _init_work_card(self, layout: QVBoxLayout) -> None:
        """
        构建核心操作卡片容器，并组装路径与参数子组件。

        :param layout: 主视图的垂直布局
        """
        self.work_card = CardWidget(self)
        self.work_card.setObjectName("ArchiveWorkCard")
        self.work_card.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )  # 根据内部内容自适应高度

        card_layout = QVBoxLayout(self.work_card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(14)

        self.path_list_card = PathListCard(self.work_card)  # 源目标路径动态列表
        card_layout.addWidget(self.path_list_card)

        self.options_card = ArchiveOptionsCard(self.work_card)  # 归档参数与操作选项
        card_layout.addWidget(self.options_card)

        layout.addWidget(self.work_card)

    def _init_progress_bar(self, layout: QVBoxLayout) -> None:
        """
        初始化多阶段动态进度卡片。

        :param layout: 主视图的垂直布局
        """
        self.progress_card = MultiStageProgressCard(parent=self)
        self.progress_card.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed,
        )  # 锁定进度卡片高度策略为自身自然高度
        self.progress_card.setVisible(False)  # 初始空闲状态下隐匿，保持界面整洁
        layout.addWidget(self.progress_card)

    def _init_task_queue(self, layout: QVBoxLayout) -> None:
        """
        构建可取消任务的当前队列列表。

        :param layout: 挂载队列卡片的父级垂直布局
        """
        # -------------------- 1. 队列卡片容器 --------------------

        self.queue_card = CardWidget(self)
        self.queue_card.setObjectName("ArchiveTaskQueueCard")  # 供 QSS 独立匹配卡片样式
        self.queue_card.setMaximumHeight(132)  # 限制队列区整体高度，避免挤压主操作区
        self.queue_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        queue_layout = QVBoxLayout(self.queue_card)
        queue_layout.setContentsMargins(14, 10, 14, 10)
        queue_layout.setSpacing(6)

        # -------------------- 2. 状态标题 --------------------

        self.queue_title = QLabel(
            ArchiveViewText.QUEUE_TITLE_FORMAT.format(running=0, queued=0), self.queue_card
        )  # 初始计数置零，由队列刷新逻辑动态同步
        queue_layout.addWidget(self.queue_title)

        # -------------------- 3. 滚动列表区域 --------------------

        self.queue_scroll = QScrollArea(self.queue_card)
        self.queue_scroll.setWidgetResizable(True)  # 允许内部行容器随视口宽度自适应
        self.queue_scroll.setFrameShape(QFrame.Shape.NoFrame)  # 去除原生边框，融入卡片视觉
        self.queue_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # 禁用横向滚动条，防止行项溢出
        self.queue_scroll.setMaximumHeight(86)  # 约容纳 2-3 行任务条目，超出时内部滚动

        self.queue_rows = QWidget(self.queue_scroll)
        self.queue_rows_layout = QVBoxLayout(self.queue_rows)
        self.queue_rows_layout.setContentsMargins(0, 0, 0, 0)
        self.queue_rows_layout.setSpacing(4)
        self.queue_scroll.setWidget(self.queue_rows)
        queue_layout.addWidget(self.queue_scroll)

        # -------------------- 4. 挂载与默认显隐 --------------------

        self.queue_card.setVisible(False)  # 无活动任务时默认隐藏，避免占用首屏空间
        layout.addWidget(self.queue_card)

    # ============================== 事件绑定 ==============================

    def _init_events(self) -> None:
        """
        绑定主视图内部组件的事件交互信号槽。
        """
        self.segment.currentItemChanged.connect(self._on_mode_switched)
        self.options_card.ACTION_REQUESTED.connect(self._on_action_triggered)

    def _load_cached_state(self) -> None:
        """
        从持久化配置恢复用户上次激活的工作模式。

        未找到有效缓存时默认使用解压模式。
        """
        cached_tab = getattr(config.settings, "archive_last_tab", "extract")
        target_tab: Literal["extract", "compress"] = cached_tab if cached_tab in ("extract", "compress") else "extract"

        self._current_mode = target_tab  # 阻止初始化信号，避免无效写盘
        self.segment.blockSignals(True)
        self.segment.setCurrentItem(target_tab)
        self.segment.blockSignals(False)

        self.options_card.switch_mode(target_tab)

    def _on_mode_switched(self, route_key: str) -> None:
        """
        响应顶部解压/压缩模式切换。

        :param route_key: 模式标识，"extract" 或 "compress"
        """
        mode: Literal["extract", "compress"] = route_key if route_key in ("extract", "compress") else "extract"
        self._current_mode = mode
        config.update_setting("archive_last_tab", mode)  # 保存当前模式，便于下次启动时恢复
        self.options_card.switch_mode(mode)  # 将模式切换同步到参数配置卡片

    # ============================== 任务提交与平滑进度槽 ==============================

    def _on_action_triggered(self) -> None:
        """
        固化当前表单参数并追加至串行任务队列。
        """
        # -------------------- 1. 校验输入目标 --------------------

        sources = self.path_list_card.get_source_paths()  # 获取并清洗源目标路径
        if not sources:
            logger.warning(ArchiveViewText.WARN_NO_SOURCES)
            return

        # -------------------- 2. 固化模式与参数 --------------------

        raw_mode = str(self._current_mode)  # 先统一转字符串，避免实例属性推断为宽泛类型
        mode: Literal["extract", "compress"] = (
            "extract" if raw_mode == "extract" else "compress"
        )  # 提交时锁定模式与参数，后续编辑表单不影响已入队任务
        params = (
            self.options_card.get_extract_params(sources)
            if mode == "extract"
            else self.options_card.get_compress_params(sources)
        )

        # -------------------- 3. 归一化引擎与标题 --------------------

        raw_engine = getattr(config.settings, "general_archive_engine", "bz")  # 读取配置引擎，异常值回退至默认引擎
        engine_name: Literal["bz", "7z"] = "7z" if raw_engine == "7z" else "bz"  # 显式收窄为字面量联合类型，消除 IDE 报错

        names = [Path(path).name or path for path in sources]
        name_summary = "、".join(names[:2]) + (
            ArchiveViewText.TASK_ITEMS_MORE_FORMAT.format(count=len(names)) if len(names) > 2 else ""
        )
        action = (
            ArchiveViewText.TASK_ACTION_EXTRACT if mode == "extract" else ArchiveViewText.TASK_ACTION_COMPRESS
        )

        # -------------------- 4. 入队与调度触发 --------------------

        task = ArchiveTaskEntry(
            task_id=self._next_task_id,
            mode=mode,
            params=params,
            engine_name=engine_name,
            title=ArchiveViewText.TASK_TITLE_FORMAT.format(action=action, summary=name_summary),
        )
        self._next_task_id += 1
        self._task_entries.append(task)
        self._refresh_task_queue()

        self._cleanup_timer.stop()  # 新任务入队后取消待执行的清理计时器
        if self.worker is None:
            QTimer.singleShot(0, self._start_next_task)  # 先返回事件循环绘制队列与进度，再启动工作线程

    def _start_next_task(self) -> None:
        """
        按提交顺序启动下一项等待任务。

        在无活动工作线程时挑选首条 `queued` 任务，初始化进度卡片、绑定信号并启动后台线程。
        """
        # -------------------- 1. 并发守卫与队列取件 --------------------

        if self.worker is not None:
            return

        task = next((entry for entry in self._task_entries if entry.state == "queued"), None)  # 按 FIFO 顺序获取首条待执行任务
        if task is None:
            self._refresh_task_queue()
            return

        # -------------------- 2. 界面收起与任务激活 --------------------

        self._cleanup_timer.stop()  # 取消上一批任务收尾后的延迟清理
        if getattr(config.settings, "general_auto_collapse_options", True):
            self.options_card.collapse_more_panel(silent=True)  # 执行期间自动折叠高级参数，减少界面干扰

        task.state = "running"
        self._active_task_id = task.task_id
        self._refresh_task_queue()  # 立即刷新队列状态为“正在执行”
        self._display_detail_pct = -1.0  # 重置平滑进度基准，避免沿用上轮百分比
        self.progress_card.setVisible(True)

        # -------------------- 3. 构建工作线程与进度基线 --------------------

        worker: ArchiveExtractWorker | ArchiveCompressWorker  # 显式收窄联合类型，便于 PySide/PyQt 信号静态分析
        if task.mode == "extract":
            stages = ArchiveExtractWorker.get_stages()
            worker = ArchiveExtractWorker(task.params, self, engine_name=task.engine_name)
        else:
            stages = ArchiveCompressWorker.get_stages()
            worker = ArchiveCompressWorker(task.params, self, engine_name=task.engine_name)
        self.worker = worker

        if isinstance(task.params, ArchiveExtractParams):
            batch_total = len(task.params.source_path) if isinstance(task.params.source_path, list) else 1
        else:
            batch_total = len(task.params.sources)
        self.progress_card.start_task(stages=stages, batch_total=batch_total)

        # -------------------- 4. 信号绑定与线程启动 --------------------

        task_id = task.task_id  # 固化任务 ID，防止 lambda 闭包捕获循环/后续重入变量
        worker.BATCH_TOTAL_READY.connect(self.progress_card.set_batch_total)
        worker.STAGE_CHANGED.connect(self._on_worker_stage_changed)
        worker.STAGE_FAILED.connect(lambda message, current_id=task_id: self._record_task_error(current_id, message))
        worker.TASK_FINISHED.connect(lambda results, current_id=task_id: self._record_task_results(current_id, results))
        cast(Any, worker.finished).connect(
            lambda current_id=task_id, current_worker=worker:
            self._on_worker_thread_finished(current_id, current_worker)
        )  # QThread.finished 在部分 PySide6 类型桩中误标为 Signal，cast 消除误报且不改运行时行为

        worker.start()
        self._smooth_timer.start()  # 启动进度条平滑插值定时器

    def _refresh_task_queue(self) -> None:
        """
        根据当前任务状态重绘队列行，不改变已提交任务的参数。
        """
        # -------------------- 1. 清空旧队列行 --------------------

        while self.queue_rows_layout.count():
            item = self.queue_rows_layout.takeAt(0)  # 逐项拆离布局，避免残留控件占用高度
            if item.widget():
                item.widget().deleteLater()  # 交由 Qt 事件循环安全释放，防止重绘期崩溃

        if not self._task_entries:
            self.queue_card.setVisible(False)  # 无任务时隐藏队列卡片，释放工作台空间
            return

        # -------------------- 2. 统计并更新队列摘要 --------------------

        queued_count = sum(task.state == "queued" for task in self._task_entries)
        running_count = sum(task.state in ("running", "canceling") for task in self._task_entries)  # 终止中的任务仍计入活动占用
        self.queue_title.setText(
            ArchiveViewText.QUEUE_TITLE_FORMAT.format(running=running_count, queued=queued_count)
        )

        # -------------------- 3. 逐项构建任务行 --------------------

        for task in self._task_entries:
            row = QWidget(self.queue_rows)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(4, 2, 4, 2)
            row_layout.setSpacing(8)

            status = {
                "running": ArchiveViewText.QUEUE_STATUS_RUNNING,
                "canceling": ArchiveViewText.QUEUE_STATUS_CANCELING,
                "queued": ArchiveViewText.QUEUE_STATUS_QUEUED,
            }[task.state]  # 将内部状态键映射为界面展示文案
            label = QLabel(f"{status}：{task.title}", row)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)  # 允许长标题在弹性列内省略/截断而不撑宽卡片
            label.setToolTip(task.title)
            row_layout.addWidget(label, 1)

            button_text = (
                ArchiveViewText.QUEUE_BUTTON_CANCELING
                if task.state == "canceling"
                else ArchiveViewText.QUEUE_BUTTON_CANCEL
                if task.state == "running"
                else ArchiveViewText.QUEUE_BUTTON_REMOVE
            )  # 按运行态区分“取消中/取消/移除”动作语义
            button = QPushButton(button_text, row)
            button.setEnabled(task.state != "canceling")  # 终止中的任务禁用重复点击，防止并发撤回
            button.clicked.connect(
                lambda checked=False, current_id=task.task_id: self._cancel_task(current_id)
            )  # 绑定固化后的 task_id，避免循环变量闭包污染
            row_layout.addWidget(button)

            self.queue_rows_layout.addWidget(row)

        # -------------------- 4. 显示队列卡片 --------------------

        self.queue_card.setVisible(True)

    def _cancel_task(self, task_id: int) -> None:
        """
        移除等待任务，或请求正在执行的任务在安全边界停止。

        :param task_id: 目标任务的唯一序号
        """
        # -------------------- 1. 查找目标任务 --------------------

        task = next((entry for entry in self._task_entries if entry.task_id == task_id), None)  # 按 ID 定位队列条目，未命中则忽略
        if task is None:
            return

        # -------------------- 2. 移除等待中任务 --------------------

        if task.state == "queued":
            self._task_entries.remove(task)  # 尚未启动的任务可直接出队，不影响当前执行流
            logger.info(ArchiveViewText.LOG_TASK_REMOVED.format(title=task.title))
            self._refresh_task_queue()
            return

        # -------------------- 3. 请求中止运行中任务 --------------------

        if task.state == "running" and self.worker is not None:
            task.cancel_requested = True  # 标记协作取消意图，供收尾/调度逻辑校验
            task.state = "canceling"  # 切换为取消中，防止重复触发中止
            self.worker.cancel()  # 当前引擎调用完成后，Worker 会在单项边界停止后续工作
            self._refresh_task_queue()  # 同步按钮禁用状态与队列提示

    def _record_task_error(self, task_id: int, message: str) -> None:
        """
        缓存工作线程错误，等待线程完全退出后统一更新界面。

        :param task_id: 目标任务的唯一序号
        :param message: 工作线程上报的错误或失败描述
        """
        # -------------------- 1. 定位并回写错误 --------------------

        task = next((entry for entry in self._task_entries if entry.task_id == task_id), None)  # 按任务 ID 匹配对应队列条目
        if task is not None:
            task.error = message  # 暂存错误信息，避免线程退出前提前触发界面状态切换

    def _record_task_results(self, task_id: int, results: list[ArchiveResult]) -> None:
        """
        暂存当前队列项的执行结果。

        :param task_id: 目标任务的唯一序号
        :param results: 工作线程产出的归档结果列表
        """
        # -------------------- 1. 定位并回写结果 --------------------

        task = next((entry for entry in self._task_entries if entry.task_id == task_id), None)  # 按任务 ID 匹配对应队列条目
        if task is not None:
            task.results = results  # 缓存结果快照，供线程退出后统一统计与展示通知

    def _on_worker_thread_finished(self, task_id: int, worker: ArchiveBaseWorker) -> None:
        """
        在线程完全退出后收尾当前任务，并继续运行队列中的下一项。

        :param task_id: 已结束任务对应的唯一序号
        :param worker: 触发 `finished` 信号的归档工作线程实例
        """
        # -------------------- 1. 校验归属与过期回调 --------------------

        task = next((entry for entry in self._task_entries if entry.task_id == task_id), None)  # 定位已完成的队列条目
        if task is None or self._active_task_id != task_id:
            worker.deleteLater()  # 过期或已被替换的线程回调仅做安全销毁，避免误改当前状态
            return

        # -------------------- 2. 停止轮询并清理活动引用 --------------------

        self._smooth_timer.stop()  # 停止进度条插值定时器，防止线程退出后继续读取状态
        results = task.results or []  # 固化结果快照，供后续通知使用
        was_cancelled = task.cancel_requested  # 固化取消标记，区分主动中止与正常/异常结束
        self._task_entries.remove(task)  # 从队列移除已完成条目
        self._active_task_id = None  # 清空当前活动任务标识
        self.worker = None  # 释放线程引用，允许下一轮调度创建新 Worker
        worker.deleteLater()  # 交由 Qt 事件循环安全回收 QThread 对象

        # -------------------- 3. 更新进度卡片终态 --------------------

        has_next = any(entry.state == "queued" for entry in self._task_entries)  # 提前判断队列中是否仍有待执行任务
        if was_cancelled:
            self.progress_card.cancel_task(ArchiveViewText.STATUS_TASK_CANCELED)  # 优先展示取消终态，覆盖中途残留错误
        elif task.error:
            self.progress_card.fail_task(task.error)  # 展示工作线程缓存的失败原因
        else:
            finish_desc = (
                ArchiveViewText.STATUS_EXTRACT_ALL_FINISHED
                if task.mode == "extract"
                else ArchiveViewText.STATUS_COMPRESS_ALL_FINISHED
            )  # 按归档模式匹配全流程完成文案
            self.progress_card.finish_task(finish_desc)

        # -------------------- 4. 队列联动与结果通知 --------------------

        self._refresh_task_queue()  # 同步队列计数与行项显示
        if has_next:
            QTimer.singleShot(0, self._start_next_task)  # 让出事件循环完成 UI 终态绘制后再启动下一项
        else:
            self._schedule_hide_progress()  # 队列清空后安排进度卡片延迟隐藏

        if not was_cancelled and not task.error:
            self._notify_task_results(task.mode, results)  # 仅在正常完成时弹出结果通知，取消或失败不重复打扰

    def _notify_task_results(self, mode: Literal["extract", "compress"], results: list[ArchiveResult]) -> None:
        """
        按任务提交时记录的模式汇报成功与失败数量。

        :param mode: 任务提交时固化的归档模式（解压或压缩）
        :param results: 单项归档执行结果列表
        """
        # -------------------- 1. 空结果守卫与统计 --------------------

        if not results:
            return  # 无结果记录时不弹出通知，避免空提示干扰

        success_count = sum(1 for result in results if result.success)
        fail_count = len(results) - success_count  # 派生失败计数，保证总数与 results 一致

        # -------------------- 2. 匹配模式文案模板 --------------------

        if mode == "extract":
            title_ok, content_ok = ArchiveViewText.NOTIFY_EXTRACT_SUCCESS_TITLE, ArchiveViewText.NOTIFY_EXTRACT_SUCCESS_CONTENT
            title_fail, content_fail = ArchiveViewText.NOTIFY_EXTRACT_FAIL_TITLE, ArchiveViewText.NOTIFY_EXTRACT_FAIL_CONTENT
        else:
            title_ok, content_ok = ArchiveViewText.NOTIFY_COMPRESS_SUCCESS_TITLE, ArchiveViewText.NOTIFY_COMPRESS_SUCCESS_CONTENT
            title_fail, content_fail = ArchiveViewText.NOTIFY_COMPRESS_FAIL_TITLE, ArchiveViewText.NOTIFY_COMPRESS_FAIL_CONTENT

        # -------------------- 3. 弹出结果通知 --------------------

        if fail_count == 0:
            InfoBar.success(
                title=title_ok,
                content=content_ok.format(count=success_count),
                parent=self,
                position=InfoBarPosition.TOP_RIGHT,
                duration=3500,
            )  # 全部成功使用较短停留时长
        else:
            InfoBar.warning(
                title=title_fail,
                content=content_fail.format(success=success_count, fail=fail_count),
                parent=self,
                position=InfoBarPosition.TOP_RIGHT,
                duration=5000,
            )  # 存在失败项时延长停留时间，便于引导查看日志

    def _on_worker_stage_changed(
            self,
            stage_idx: int,
            desc: str,
            detail_pct: int,
            batch_curr: int,
            batch_total: int,
    ) -> None:
        """
        接收后台 Worker 抛出的真实进度，将其设为“目标值”，由定时器平滑追赶。

        :param stage_idx: 当前阶段索引序号，从 0 开始
        :param desc: 当前任务状态描述文本
        :param detail_pct: 当前单项任务进度百分比；-1 表示不确定进度
        :param batch_curr: 当前已完成的批次任务数量
        :param batch_total: 当前批次任务总数量
        """
        self._target_stage_idx = stage_idx
        self._target_desc = desc
        self._target_batch_curr = batch_curr
        self._target_batch_total = batch_total

        # -------------------- 更新目标细节进度与不确定状态兜底 --------------------

        if detail_pct >= 0:
            self._target_detail_pct = detail_pct
        else:
            self._target_detail_pct = -1
            self._display_detail_pct = -1.0  # 不确定进度时直接重置显示

    def _on_update_smooth_progress(self) -> None:
        """
        高频定时器槽函数：实现磁铁般的平滑追赶算法，杜绝进度条跳跃。
        """
        if self._target_detail_pct >= 0:
            if self._display_detail_pct < 0:
                self._display_detail_pct = float(self._target_detail_pct)

            diff = self._target_detail_pct - self._display_detail_pct  # 差值平滑靠近（每次推进差距的 25%）
            if abs(diff) > 0.1:
                self._display_detail_pct += diff * 0.25
            else:
                self._display_detail_pct = float(self._target_detail_pct)

            render_pct = int(self._display_detail_pct)
        else:
            render_pct = -1

        self.progress_card.update_progress(
            stage_idx=self._target_stage_idx,
            desc=self._target_desc,
            detail_pct=render_pct,
            batch_curr=self._target_batch_curr,
            batch_total=self._target_batch_total,
        )  # 将平滑处理后的数值驱动底层 MultiStageProgressCard 渲染

    def _schedule_hide_progress(self) -> None:
        """
        统一调度进度卡片延时隐藏与选项面板复原。
        """
        self._cleanup_timer.start(self.PROGRESS_AUTO_HIDE_MS)

    def _on_progress_cleanup(self) -> None:
        """
        定时器到期后的清理回调。

        仅在当前无运行中的任务时，隐藏进度条卡片；若开启了自动折叠偏好，恢复“更多选项”原先的展开状态。
        """
        if (self.worker is not None and self.worker.isRunning()) or self._task_entries:
            return

        self.progress_card.setVisible(False)
        if getattr(config.settings, "general_auto_collapse_options", True):
            self.options_card.restore_more_panel()

    def _cleanup_resources(self) -> None:
        """
        组件销毁时安全停止后台线程与活跃定时器，防止野指针与回调崩溃。
        """
        try:
            self._smooth_timer.stop()
            self._cleanup_timer.stop()

            if self.worker is not None and self.worker.isRunning():
                self.worker.stop()
                self.worker.wait(1500)
        except (RuntimeError, AttributeError):
            pass
