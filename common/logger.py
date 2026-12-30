import sys
import threading
import traceback
from collections import deque
from collections.abc import Callable
from pathlib import Path

from cdfuc import LogFuc, TimeFuc

from common.config import config


# ============================== 核心应用日志管理器 ==============================

class Logger:
    """
    应用层日志管理器。

    专注于全局未捕获异常钩子（Crash 捕获）、重复日志抑制，并将核心日志与文件落盘、UI 广播完全委托给底层 cdfuc.LogFuc。
    """

    def __init__(
            self,
            level: str = "INFO",
            save_log: bool = True,
            dedup_time: float = 5.0,
            max_history: int = 1000,
            log_dir: str | Path | None = None,
    ) -> None:
        """
        初始化应用日志管理器。

        :param level: 最低打印日志等级 ('DEBUG', 'INFO', 'WARN', 'WARNING', 'ERROR', 'CRITICAL')
        :param save_log: 是否保存日志至本地文件
        :param dedup_time: 重复日志抑制时间窗口（秒）
        :param max_history: UI 首次打开时回放的最近日志数量
        :param log_dir: 日志文件存放目录
        """
        self._level: str = level  # 设置最低日志等级
        self._save_log: bool = save_log
        self._log_dir: Path | None = Path(log_dir) if log_dir is not None else None
        self._max_history: int = max(int(max_history), 0)

        self._dedup_time: float = max(float(dedup_time), 0.0)  # 重复日志抑制时间
        """
        key: level+msg
        value: {
            "last_at": float,
            "count": int
        }
        """
        self._dedup_cache: dict[str, dict[str, float | int]] = {}  # 日志去重缓存
        self._dedup_lock = threading.RLock()  # 保护多线程同时写入时的去重状态

        self._history: deque[tuple[str, str]] = deque(maxlen=self._max_history)  # 构建可随时回放的日志列表
        self._history_lock = threading.RLock()

        # -------------------- 1. 计算本次运行的日志文件路径 --------------------

        log_file_path = None
        if self._save_log and self._log_dir is not None:
            self._log_dir.mkdir(parents=True, exist_ok=True)
            log_file_path = self._log_dir / f"log_{TimeFuc.current_time().replace(':', '-')}.txt"

        # -------------------- 2. 初始化底层 LogFuc --------------------

        LogFuc.setup(level=self._level, log_path=log_file_path, console=True)  # 全权接管文件落盘、控制台输出及 UI 事件总线
        LogFuc.add_listener(self._record_history)  # 在日志窗口打开前持续保留最近记录

        if log_file_path:
            self.info(f"日志文件已创建：{log_file_path}")

        # -------------------- 3. 挂载应用级崩溃异常钩子 --------------------

        self._hook_exception_handlers()

    # ============================== 异常钩子与崩溃捕获 ==============================

    def _handle_threading_exception(self, args: threading.ExceptHookArgs) -> None:
        """
        后台工作子线程未捕获异常的统一处理器。

        :param args: 线程异常参数元组对象
        """
        err_trace = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        self.error(f"线程 [{args.thread.name}] 发生未捕获异常：\n{err_trace}")  # 格式化堆栈并记入 ERROR

    def _handle_uncaught_exception(self, exc_type, exc_val, exc_tb) -> None:
        """
        捕获主线程未处理的全局异常。

        :param exc_type: 异常类对象
        :param exc_val: 异常实例
        :param exc_tb: 异常堆栈追踪对象
        """
        if issubclass(exc_type, KeyboardInterrupt):  # 允许用户通过 Ctrl+C 正常终止程序，不拦截中断信号
            sys.__excepthook__(exc_type, exc_val, exc_tb)
            return

        err_trace = "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
        self.error(f"主线程发生未捕获异常：\n{err_trace}")  # 捕获主线程崩溃堆栈并记录

    def _hook_exception_handlers(self) -> None:
        """
        挂载主线程与子线程的未捕获异常钩子。
        """
        sys.excepthook = self._handle_uncaught_exception
        threading.excepthook = self._handle_threading_exception

    # ============================== 核心管道调度 ==============================

    def _log(self, msg: str, level: str) -> None:
        """
        应用层核心日志调度：执行重复日志抑制后，委派给 LogFuc 派发。

        :param msg: 日志正文内容
        :param level: 日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL）
        """
        should_emit, suppressed = self._should_emit(msg, level)  # 判断当前日志是否应该输出
        if not should_emit:
            return

        if suppressed > 0:  # 如果之前存在被抑制的重复日志，则在本次日志中说明
            msg = f"{msg} (已合并抑制 {suppressed} 条重复日志)"

        LogFuc.log(msg, level=level)  # 将格式化与输出交由标准库封装的 LogFuc 统一处理

    # ============================== 重复抑制算法 ==============================

    def _should_emit(self, msg: str, level: str) -> tuple[bool, int]:
        """
        判断当前日志是否应该输出（防刷屏去重）。

        :param msg: 日志内容
        :param level: 日志等级
        :return: (是否输出, 被抑制的重复次数)
        """
        with self._dedup_lock:
            if self._dedup_time <= 0.0:
                return True, 0

            now = TimeFuc.monotonic()  # 记录当前单调时间
            key = f"{level}: {msg}"  # 等级 + 内容共同构成去重 Key
            self._clean_cache(now)  # 清理过期缓存

            record = self._dedup_cache.get(key)  # 获取历史记录
            if record is None:  # 无历史记录时，生成第一次记录
                self._dedup_cache[key] = {"last_at": now, "count": 0}
                return True, 0

            if now - float(record["last_at"]) <= self._dedup_time:  # 若记录在抑制时间窗口内，更新记录信息；不更新起始时间，防止永久饥饿
                record["count"] += 1
                return False, 0

            suppressed = int(record["count"])  # 超过时间窗口，再次输出
            record["last_at"] = now
            record["count"] = 0

            return True, suppressed

    def _clean_cache(self, now: float) -> None:
        """
        清理已经超过重复抑制时间窗口的日志缓存。

        :param now: 当前运行时间
        """
        with self._dedup_lock:
            expired_keys = [
                key
                for key, record in self._dedup_cache.items()
                if now - float(record["last_at"]) > self._dedup_time
            ]  # 统计日志缓冲池中的过期条目

            for key in expired_keys:  # 清理过期条目
                del self._dedup_cache[key]

    # ============================== 动态配置接口 ==============================

    def set_level(self, level: str) -> None:
        """
        动态调整全局日志过滤级别。

        :param level: 级别字符串或数值
        """
        self._level = str(level)
        LogFuc.setup(level=self._level)

    def set_save_log(self, save_log: bool) -> None:
        """
        动态开启或关闭日志文件持久化。

        :param save_log: 是否保存至文件
        """
        self._save_log = bool(save_log)

        log_file_path = None
        if self._save_log and self._log_dir is not None:
            self._log_dir.mkdir(parents=True, exist_ok=True)
            log_file_path = self._log_dir / f"log_{TimeFuc.current_time().replace(':', '-')}.txt"

        LogFuc.setup(level=self._level, log_path=log_file_path, console=True)  # 动态重置 LogFuc 的文件落盘状态

        if log_file_path:
            self.info(f"日志文件已创建：{log_file_path}")

    def set_dedup_time(self, dedup_time: float) -> None:
        """
        动态调整重复日志去重时间窗口。

        :param dedup_time: 抑制窗口时长（秒），设为 0 即停用去重
        """
        with self._dedup_lock:
            self._dedup_time = max(float(dedup_time), 0.0)
            if self._dedup_time == 0.0:  # 窗口缩短或关闭时清理现有去重缓存，避免旧窗口残留
                self._dedup_cache.clear()

    def set_max_history(self, max_history: int) -> None:
        """
        动态调整历史日志缓存上限，并保留最新的指定数量记录。

        :param max_history: 历史日志数量上限
        """
        limit = max(int(max_history), 0)
        with self._history_lock:
            if limit == self._max_history:
                return

            self._history = deque(self._history, maxlen=limit)
            self._max_history = limit

    # ============================== 历史回放与监听器管理 ==============================

    def _record_history(self, msg: str, level: str) -> None:
        """
        在线程安全的环形缓冲区中保存已格式化日志。

        :param msg: 已格式化的日志正文
        :param level: 日志级别
        """
        with self._history_lock:
            self._history.append((msg, level))

    def add_listener_with_history(self, callback: Callable[[str, str], None]) -> list[tuple[str, str]]:
        """
        原子注册 UI 监听器并返回最近日志，避免注册与回放之间漏掉新日志。

        :param callback: 接收消息的回调函数
        :return: 最近日志列表，每项为 (格式化正文, 级别)
        """
        with self._history_lock:
            LogFuc.add_listener(callback)
            return list(self._history)

    def clear_history(self) -> None:
        """
        清空日志窗口回放缓冲区。
        """
        with self._history_lock:
            self._history.clear()

    @staticmethod
    def add_listener(callback: Callable[[str, str], None]) -> None:
        """
        注册 UI 日志监听器。

        :param callback: 接收消息的回调函数
        """
        LogFuc.add_listener(callback)

    @staticmethod
    def remove_listener(callback: Callable[[str, str], None]) -> None:
        """
        注销 UI 日志监听器。

        :param callback: 待移除的回调函数
        """
        LogFuc.remove_listener(callback)

    # ============================== 公开日志接口 ==============================

    def debug(self, msg: str) -> None:
        """
        记录 DEBUG 级别日志。

        :param msg: 日志内容
        """
        self._log(msg, "DEBUG")

    def info(self, msg: str) -> None:
        """
        记录 INFO 级别日志。

        :param msg: 日志内容
        """
        self._log(msg, "INFO")

    def warning(self, msg: str) -> None:
        """
        记录 WARNING 级别日志。

        :param msg: 日志内容
        """
        self._log(msg, "WARNING")

    def error(self, msg: str) -> None:
        """
        记录 ERROR 级别日志。

        :param msg: 日志内容
        """
        self._log(msg, "ERROR")

    def critical(self, msg: str) -> None:
        """
        记录 CRITICAL 级别致命错误日志。

        :param msg: 日志内容
        """
        self._log(msg, "CRITICAL")

    # ============================== 阶段分割语法糖 ==============================

    def info_task(self, title: str, width: int = 40) -> None:
        """
        输出一级顶层任务分割标题（等号风格）。

        :param title: 标题内容
        :param width: 标题总宽度
        """
        side_len = max((width - len(title) - 2) // 2, 3)
        divider = "=" * side_len
        self.info(f"{divider} {title} {divider}")

    def info_phase(self, title: str, width: int = 40) -> None:
        """
        输出二级任务阶段分割标题（减号风格）。

        :param title: 标题内容
        :param width: 标题总宽度
        """
        side_len = max((width - len(title) - 2) // 2, 3)
        divider = "-" * side_len
        self.info(f"{divider} {title} {divider}")


logger: Logger = Logger(
    level=getattr(config.settings, "general_log_level", "INFO"),
    save_log=getattr(config.settings, "general_save_log", True),
    dedup_time=getattr(config.settings, "general_dedup_time", 5.0),
    max_history=getattr(config.settings, "general_max_history", 1000),
    log_dir=getattr(config, "LOG_DIR", None),
)  # 导出模块级全局单例
