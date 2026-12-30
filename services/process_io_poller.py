import os
import threading
from typing import Literal

import psutil
from PySide6.QtCore import QThread, Signal
from cdfuc import PathFuc, TimeFuc


class ProcessIoPoller(QThread):
    """
    通用进程级内核 I/O 进度计算与轮询线程。

    职责说明：
        - 彻底规避 Windows 文件独占写锁冲突（不直接去读写目标文件）；
        - 免疫全局盘符其他软件（如浏览器下载、系统更新）带来的环境噪声干扰；
        - 完美支持压缩（'read' 模式：统计源文件读取量）与解压（'write' 模式：统计目标盘写入量）；
        - 进度输出最高限制在 98%，最后的 100% 终态交由主任务的成功契约信号负责一键拉满。
    """

    POLL_UPDATED = Signal(
        "qint64", "qint64", int, str  # type: ignore
    )  # 信号参数定义：(当前已处理字节数, 预期总字节数, 平滑进度百分比 [0~98], 格式化后的瞬时速率文本)

    def __init__(
            self,
            expected_total_bytes: int,
            engine_name: str = "bz",
            mode: Literal["read", "write"] = "read",
            interval_ms: int = 200,
            parent=None,
    ) -> None:
        """
        初始化进程 I/O 轮询器。

        :param expected_total_bytes: 任务预期总字节数（压缩传源文件总大小，解压传 analyze 的 total_orig）
        :param engine_name: 压缩引擎标识名称，支持 'bz' 或 '7z'
        :param mode: 追踪模式 - 'read'（压缩：追踪磁盘读取）或 'write'（解压：追踪磁盘写入）
        :param interval_ms: 轮询采样周期，单位毫秒，默认 200ms（最低限制 50ms）
        :param parent: 父级 Qt 对象，默认为 None
        """
        super().__init__(parent=parent)

        self._expected_total: int = max(1, expected_total_bytes)  # 至少保持 1，防止分母为 0 异常
        self._engine_filename: str = "bz.exe" if engine_name.lower() == "bz" else "7z.exe"
        self._mode: Literal["read", "write"] = mode
        self._interval_ms: int = max(50, interval_ms)  # 限制最低采样周期，避免轮询过于频繁造成额外系统开销
        self._last_pct: int = 0  # 保存上一次计算得到的进度，确保进度条不会因为系统空间波动而回退

        self._parent_pid: int = os.getpid()  # 仅跟踪当前 Honbako 进程启动的引擎，避免误操作系统中的其他归档任务
        self._process_lock = threading.Lock()
        self._target_process: psutil.Process | None = None
        self._cancel_requested = threading.Event()

    # ============================== 进程查找与取消控制 ==============================

    def find_engine_process(self) -> psutil.Process | None:
        """
        查找当前 Honbako 进程直接启动的归档引擎子进程。

        :return: 锁定的 psutil.Process 实例，未找到时返回 None
        """
        try:
            children = psutil.Process(self._parent_pid).children(recursive=False)  # 仅检查直接子进程，避免误匹配其他进程树中的同名进程
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return None

        for proc in children:
            try:
                name = proc.name()
                if name and name.lower() == self._engine_filename.lower():
                    return proc
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue  # 忽略已消亡、无权限访问或僵尸进程带来的异常干扰
        return None

    def cancel_engine_process(self) -> None:
        """
        请求终止本任务启动的归档子进程，不等待子进程退出以免阻塞界面。
        """
        self._cancel_requested.set()
        with self._process_lock:  # 在锁内获取进程引用，避免与其他线程更新目标进程时发生竞争
            target_proc = self._target_process

        if target_proc is not None:
            try:
                if target_proc.is_running():  # 仅发送终止信号，不等待进程退出，避免阻塞调用线程
                    target_proc.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):  # 进程可能已退出、无权访问或处于僵尸状态，无需额外处理
                pass

    # ============================== 线程主循环 ==============================

    def run(self) -> None:
        """
        执行内核 I/O 轮询主循环。

        生命周期：
            1. 启动后周期性扫描系统寻找目标引擎进程的实例；
            2. 成功锁定后，高频向 psutil 查询指定进程的读写字节计数；
            3. 结合时间戳计算瞬时速率，将实际处理量映射为 0~98% 的单调递增平滑进度并通过信号发出。
        """
        self._last_pct = 0
        target_proc: psutil.Process | None = None

        # -------------------- 阶段一：捕获引擎子进程 --------------------

        for _ in range(25):  # 最多等待 5 秒（25 * 200ms），等待异步子进程完全拉起
            if self.isInterruptionRequested():
                return
            target_proc = self.find_engine_process()
            if target_proc:
                try:
                    _ = target_proc.io_counters()  # 预检 I/O 计数接口，确认进程仍然有效且当前进程具备访问权限
                    with self._process_lock:
                        self._target_process = target_proc
                    if self._cancel_requested.is_set():  # 处理进程捕获期间到达的取消请求，避免引擎启动后遗漏终止操作
                        self.cancel_engine_process()
                        return
                    break
                except (psutil.AccessDenied, psutil.NoSuchProcess, AttributeError):
                    target_proc = None
            self.msleep(200)

        if not target_proc:
            return  # 超时未捕捉到有效引擎进程，安全退出轮询线程

        last_value: int = 0
        last_time: float = TimeFuc.monotonic()

        # -------------------- 阶段二：持续监控吞吐量与进度换算 --------------------

        while not self.isInterruptionRequested():
            if self._cancel_requested.is_set():
                self.cancel_engine_process()
                try:
                    target_proc.wait(timeout=1)  # 等待引擎最多 1 秒，避免取消操作长期阻塞轮询线程
                except (psutil.NoSuchProcess, psutil.TimeoutExpired, psutil.AccessDenied):
                    pass
                break

            self.msleep(self._interval_ms)
            if self.isInterruptionRequested():
                break

            try:
                if not target_proc.is_running():  # 目标进程退出后停止采样，避免继续读取无效的 I/O 计数
                    break
                io = target_proc.io_counters()
                current_value = io.read_bytes if self._mode == "read" else io.write_bytes  # 根据当前工作模式选择读取或写入字节数
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                break

            if current_value == 0 and last_value > 0:  # 累计计数归零且此前已有有效记录，通常意味着进程状态发生变化或任务已结束
                break

            now = TimeFuc.monotonic()  # 根据相邻两次采样的字节增量和时间差计算瞬时吞吐速率
            elapsed = max(0.001, now - last_time)
            bytes_per_sec = max(0, int((current_value - last_value) / elapsed))

            last_value = current_value
            last_time = now

            # -------------------- 进度换算与单调递增保护 --------------------

            ratio = current_value / self._expected_total
            calc_pct = min(98, int(ratio * 100))  # 封顶 98%，留出最后 2% 给终态完成信号
            calc_pct = max(self._last_pct, calc_pct)  # 强制保证进度条只增不减，绝不倒退
            self._last_pct = calc_pct

            speed_text = f"{PathFuc.utility.convert(int(bytes_per_sec))}/s"  # 格式化瞬时速率文案并向外发射更新信号
            self.POLL_UPDATED.emit(current_value, self._expected_total, calc_pct, speed_text)

    # ============================== 对外公共接口 ==============================

    def stop(self) -> None:
        """
        请求安全终止轮询线程。

        向 Qt 线程模型发出中断请求，并限制等待时长避免主线程阻塞。
        """
        self.requestInterruption()
        self.quit()
        self.wait(500)
