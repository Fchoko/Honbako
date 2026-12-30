from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtCore import Qt
from cdfuc import PathFuc

from common import logger
from engines.archive import ArchiveResult
from services import ProcessIoPoller


class ArchiveBaseWorker(QThread):
    """
    归档任务抽象工作线程基类。

    利用模板方法模式统一管理压缩与解压任务的多阶段生命周期：
        1. 扫描与检索待处理目标；
        2. 执行业务前置处理；
        3. 执行单项核心任务，并挂接 ProcessIoPoller 进行内核级 I/O 进度追踪；
        4. [可选] 归档完整性测试（仅压缩且开启测试时存在）；
        5. 汇总任务结果并执行收尾处理。
    """

    STAGE_CHANGED = Signal(int, str, int, int, int)  # 阶段分发: (阶段索引, 阶段描述, 当前阶段百分比, 当前批次索引, 批次总数)
    BATCH_TOTAL_READY = Signal(int)  # 扫描完成后同步总数: (总数)
    STAGE_FAILED = Signal(str)  # 异常中断信号: (错误信息)
    TASK_FINISHED = Signal(list)  # 任务全部完成通知: (结果列表)

    def __init__(self, parent: QObject | None = None) -> None:
        """
        初始化归档任务工作线程基类。

        :param parent: 父级 Qt 对象，默认为 None
        """
        super().__init__(parent=parent)

        self._poller: ProcessIoPoller | None = None
        self._is_cancelled: bool = False

    @staticmethod
    def get_stages() -> tuple[str, ...]:
        """
        获取当前任务的阶段定义列表。

        子类可根据具体配置动态重写此方法返回对应的阶段名称序列。

        :return: 阶段名称元组
        """
        return "扫描检索", "业务预处理", "执行任务", "校验收尾"

    # ============================== 线程生命周期与调度控制 ==============================

    def stop(self) -> None:
        """
        响应外部强制中止或窗口关闭请求。

        触发任务取消标志，请求中断并在事件循环挂载时请求退出。
        """
        self.cancel()
        self.requestInterruption()
        self.quit()

    def cancel(self) -> None:
        """
        请求取消当前批处理任务。

        设置取消标志后，当前任务会在可响应的任务边界停止继续处理；如果 I/O 轮询线程正在运行，则同时请求其停止。
        """
        self._is_cancelled = True

        if self._poller is not None:
            self._poller.cancel_engine_process()  # 终止当前归档子进程，由工作线程完成清理与结果收尾

    def _on_poller_updated(
            self,
            processed_bytes: int,
            total_bytes: int,
            pct: int,
            speed_str: str,
            current_idx: int,
            total_count: int,
            name: str,
    ) -> None:
        """
        接收进程 I/O 轮询结果并转换为统一阶段进度信息。

        将 ProcessIoPoller 提供的字节数、预期总量、进度百分比及瞬时速率格式化为统一的阶段描述（纯净版），并转发至 UI。

        :param processed_bytes: 监测期间内核累计处理的字节数（压缩读 / 解压写）
        :param total_bytes: 当前任务预期总字节数
        :param pct: 平滑进度百分比，范围为 0~98
        :param speed_str: 瞬时吞吐速率字符串
        :param current_idx: 当前处理项序号，从 1 开始
        :param total_count: 当前批次目标总数
        :param name: 当前处理目标名称
        """
        processed_text = PathFuc.utility.convert(processed_bytes)
        total_text = PathFuc.utility.convert(total_bytes)
        action_verb = self.get_action_verb()

        desc = (
            f"正在{action_verb} [{current_idx}/{total_count}] {name}: "
            f"{processed_text} / ~{total_text} ({speed_str})"
        )

        self.STAGE_CHANGED.emit(2, desc, pct, current_idx - 1, total_count)  # 核心任务固定在第 3 个阶段（索引为 2）

    # ============================== 核心生命周期编排（模板方法） ==============================

    def run(self) -> None:
        """
        执行模板方法编排的标准归档任务生命周期。
        """
        stages = self.get_stages()

        if self._is_cancelled:  # 任务可能在引擎初始化期间被取消
            self.STAGE_FAILED.emit("任务已被主动中止")
            self.TASK_FINISHED.emit([])
            return

        # -------------------- 阶段 1: 扫描检索 --------------------

        targets = self._run_scan_stage(stages)
        if not targets or self._is_cancelled:
            if self._is_cancelled:
                self.STAGE_FAILED.emit("任务已被主动中止")
            self.TASK_FINISHED.emit([])
            return

        # -------------------- 阶段 2: 业务预处理 --------------------

        prepared_targets = self._run_preprocess_stage(stages, targets)
        if not prepared_targets or self._is_cancelled:
            if self._is_cancelled:
                self.STAGE_FAILED.emit("任务已被主动中止")
            self.TASK_FINISHED.emit([])
            return

        # -------------------- 阶段 3: 执行核心任务 (含单项即时后处理) --------------------

        results = self._run_execute_stage(stages, prepared_targets)
        if self._is_cancelled:
            self.STAGE_FAILED.emit("任务已被主动中止")
            self.TASK_FINISHED.emit(results)
            return

        # -------------------- 阶段 4: 汇总与收尾 --------------------

        summary_stage_idx = len(stages) - 1
        self._run_summary_stage(stages, summary_stage_idx, results, len(prepared_targets))

        self.TASK_FINISHED.emit(results)

    # ============================== 内部私有阶段编排方法 ==============================

    def _run_scan_stage(self, stages: tuple[str, ...]) -> list[str]:
        """
        执行第 1 阶段（内部索引 0）：扫描检索待处理目标。

        :param stages: 阶段名称元组
        :return: 扫描到的目标路径列表，失败时返回空列表
        """
        stage_idx = 0
        self.STAGE_CHANGED.emit(stage_idx, f"正在{stages[stage_idx]}...", -1, 0, 1)

        try:
            targets = self.collect_targets()
        except Exception as error:
            logger.error(f"目标扫描检索异常: {error}")
            self.STAGE_FAILED.emit(f"扫描异常: {error}")
            return []

        total = len(targets)
        if total == 0:
            logger.warning("未检索到符合条件的待处理目标")
            self.STAGE_CHANGED.emit(stage_idx, "未发现有效的待处理目标", 100, 0, 0)
            return []

        self.BATCH_TOTAL_READY.emit(total)
        logger.info(f"成功检索到 {total} 项目标，准备执行业务流程...")
        return targets

    def _run_preprocess_stage(self, stages: tuple[str, ...], targets: list[str]) -> list[str]:
        """
        执行第 2 阶段（内部索引 1）：业务预处理。

        :param stages: 阶段名称元组
        :param targets: 原始目标列表
        :return: 预处理后的目标列表
        """
        stage_idx = 1
        total = len(targets)

        self.STAGE_CHANGED.emit(stage_idx, f"正在执行{stages[stage_idx]}...", -1, 0, total)

        if self._is_cancelled:
            return []

        try:
            prepared_targets = self.preprocess_targets(targets)
        except Exception as error:
            logger.error(f"业务预处理阶段失败: {error}")
            self.STAGE_FAILED.emit(f"预处理异常: {error}")
            return []

        return prepared_targets

    def _run_execute_stage(self, stages: tuple[str, ...], prepared_targets: list[str]) -> list[ArchiveResult]:
        """
        执行第 3 阶段（内部索引 2）：循环处理核心归档任务、挂接 I/O 轮询并执行单项即时后处理。

        :param stages: 阶段名称元组
        :param prepared_targets: 预处理后的目标列表
        :return: 任务结果列表
        """
        stage_idx = 2
        results: list[ArchiveResult] = []
        total = len(prepared_targets)
        action_verb = self.get_action_verb()

        logger.info(f"开始进入 {stages[stage_idx]} 阶段，总计 {total} 个目标待{action_verb}...")

        for index, item_path in enumerate(prepared_targets, start=1):
            if self._is_cancelled:
                logger.warning("批处理任务已被用户主动取消")
                break

            item_p = Path(item_path)
            item_name = item_p.name
            result: ArchiveResult | None = None
            logger.info(f"[{index}/{total}] 正在{action_verb}: {item_name}")

            try:
                self.STAGE_CHANGED.emit(
                    stage_idx, f"正在准备{action_verb} [{index}/{total}]: {item_name}", -1, index - 1, total,
                )
                expected_bytes = self.estimate_item_size(item_p)
                if self._is_cancelled:
                    logger.warning("批处理任务在准备阶段被用户取消")
                    break

                self.STAGE_CHANGED.emit(
                    stage_idx, f"准备{action_verb} [{index}/{total}]: {item_name}", 0, index - 1, total,
                )

                self._poller = self.create_item_poller(item_p, expected_bytes)  # 挂接进程级内核 I/O 轮询线程
                if self._poller:
                    self._poller.POLL_UPDATED.connect(  # type: ignore
                        lambda w, t, p, s,
                               idx=index,
                               name=item_name:
                        self._on_poller_updated(w, t, p, s, idx, total, name),
                        Qt.ConnectionType.DirectConnection,  # 强制使用直接连接，规避后台 Worker 线程无事件循环导致队列信号无法派发的问题
                    )
                    self._poller.start()

                if self._is_cancelled:
                    logger.warning("归档操作启动前已收到取消请求")
                    break

                result = self.execute_single_target(item_p, index, total)  # 传入当前序号和总数
            except Exception as error:
                logger.error(f"单项{action_verb}异常，已记录失败并继续后续任务 [{item_name}]: {error}")
                result = ArchiveResult(
                    source=str(item_p),
                    success=False,
                    error=f"单项{action_verb}异常: {error}",
                )
            finally:
                if self._poller:
                    try:
                        self._poller.stop()
                    except Exception as error:
                        logger.warning(f"停止单项进度轮询失败 [{item_name}]: {error}")
                    self._poller = None

            if result is None:
                continue

            results.append(result)
            try:
                self.on_item_finished(result, item_name)
            except Exception as error:
                logger.error(f"单项{action_verb}后处理异常 [{item_name}]: {error}")
            self.STAGE_CHANGED.emit(
                stage_idx, f"已完成{action_verb} [{index}/{total}]: {item_name}", 100, index, total,
            )

        return results

    def _run_summary_stage(
            self,
            stages: tuple[str, ...],
            stage_idx: int,
            results: list[ArchiveResult],
            total: int,
    ) -> None:
        """
        执行最后阶段（汇总收尾）：完整性校验、汇总收尾。

        :param stages: 阶段名称元组
        :param stage_idx: 当前阶段索引
        :param results: 任务结果列表
        :param total: 目标总数
        """
        self.STAGE_CHANGED.emit(stage_idx, f"正在执行{stages[stage_idx]}...", -1, total, total)
        try:
            self.execute_summary(results)
        except Exception as error:
            logger.error(f"任务汇总阶段异常: {error}")
            self.STAGE_FAILED.emit(f"汇总异常: {error}")
        self.STAGE_CHANGED.emit(stage_idx, f"任务与收尾整理已全部完成", 100, total, total)

    # ========================== 子类必须重写的抽象钩子 ==========================

    def get_action_verb(self) -> str:
        """
        获取当前任务的动作名称。

        :return: 当前任务动作动词，例如 "解压" 或 "压缩"
        """
        raise NotImplementedError

    def collect_targets(self) -> list[str]:
        """
        扫描并收集待处理目标。

        :return: 待处理目标路径列表
        """
        raise NotImplementedError

    def preprocess_targets(self, targets: list[str]) -> list[str]:
        """
        执行任务开始前的业务预处理。

        :param targets: 原始目标路径列表
        :return: 预处理后的目标路径列表
        """
        raise NotImplementedError

    def estimate_item_size(self, item_p: Path) -> int:
        """
        估算单项任务的参考总字节数（作为进度分母）。

        :param item_p: 当前处理目标路径
        :return: 预期总字节数
        """
        raise NotImplementedError

    def create_item_poller(self, item_p: Path, expected_bytes: int) -> ProcessIoPoller | None:
        """
        创建当前单项任务专属的进程级 I/O 轮询器。

        :param item_p: 当前处理目标路径
        :param expected_bytes: 预期总字节数
        :return: 实例化后的 ProcessIoPoller 对象或 None
        """
        raise NotImplementedError

    def execute_single_target(self, item_p: Path, index: int = 1, total: int = 1) -> ArchiveResult:
        """
        执行单项核心归档任务。

        :param item_p: 当前待处理目标路径
        :param index: 当前项序号
        :param total: 总项数
        :return: 当前单项任务的归档执行结果
        """
        raise NotImplementedError

    def execute_summary(self, results: list[ArchiveResult]) -> None:
        """
        执行批处理任务的统一统计汇总。

        :param results: 已完成任务的结果列表
        """
        raise NotImplementedError

    # ========================== 子类可选覆写的生命周期钩子 ==========================

    @staticmethod
    def on_item_finished(result: ArchiveResult, item_name: str) -> None:
        """
        处理单项任务完成后的附加日志或状态逻辑。

        :param result: 当前单项任务执行结果
        :param item_name: 当前处理目标名称
        """
        if result.success:
            logger.info(f" [成功] {item_name} (耗时: {result.elapsed:.2f}s)")
        else:
            logger.error(f" [失败] {item_name} ({result.error})")
