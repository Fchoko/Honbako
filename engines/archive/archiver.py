from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from common import logger


@dataclass(slots=True)
class ArchiveResult:
    """归档操作（解压/压缩）单项任务执行结果实体"""

    source: str  # 输入的归档文件路径或待压缩的文件夹路径
    success: bool  # 任务是否执行成功
    target: str | list[str] = ""  # 输出目标路径，解压为目录路径，压缩为生成的压缩包列表
    password: str = ""  # 执行过程中成功命中或实际使用的密码
    elapsed: float = 0.0  # 任务执行耗时，单位为秒
    error: str = ""  # 任务失败时的错误信息
    created: bool = False  # 本次任务是否实际创建了新归档，用于安全控制源文件清理


class ArchiveBase:
    """
    归档引擎基础调度类。

    提供任务结果聚合、分流分析与批处理执行框架。
    """

    OPERATION: str = "Archive"  # 当前归档引擎的操作名称，用于日志汇总标题

    @staticmethod
    def _split_items(results: list[ArchiveResult]) -> tuple[list[ArchiveResult], list[ArchiveResult]]:
        """
        将任务执行结果列表拆分为成功列表和失败列表。

        :param results: 全量任务执行结果列表
        :return: 包含成功任务列表和失败任务列表的二元组
        """
        success_list: list[ArchiveResult] = []
        fail_list: list[ArchiveResult] = []

        for item in results:  # 根据任务执行状态将结果分别归类
            (success_list if item.success else fail_list).append(item)

        return success_list, fail_list

    @classmethod
    def summary(cls, results: list[ArchiveResult]) -> None:
        """
        输出批处理任务的汇总统计信息。

        成功项统一记录在 DEBUG 级别，失败项记录在 ERROR 级别，保持 INFO 视窗的简洁。

        :param results: 全量任务执行结果列表
        """
        success_list, fail_list = cls._split_items(results)

        logger.info_task(f"{cls.OPERATION} 任务汇总")  # 使用专用阶段分割标题语法糖
        logger.info(f"总量: {len(results)} | 成功: {len(success_list)} | 失败: {len(fail_list)}")

        for item in success_list:  # 成功项统一走 DEBUG 级别
            pwd_desc = "已使用密码" if item.password else "<无密码>"
            logger.debug(f"  [成功] {Path(item.source).name} ({pwd_desc}, 耗时: {item.elapsed:.2f}s)")

        for item in fail_list:  # 失败任务始终输出，便于定位批处理过程中的异常项
            logger.error(f"  [失败] {Path(item.source).name} ({item.error})")

    def run_batch(
            self,
            *,
            items: Iterable[str],
            handler: Callable[[str], ArchiveResult],
    ) -> list[ArchiveResult]:
        """
        执行统一的批处理任务流程。

        依次调用单项处理函数，并在全部任务完成后输出批处理汇总结果。

        :param items: 待处理目标路径集合
        :param handler:单项任务处理函数，接收目标路径并返回 ArchiveResult
        :return: 按处理顺序排列的全量任务执行结果列表
        """
        item_list = list(items)  # 固化可迭代输入，便于获取总数并支持后续按序处理
        if not item_list:
            return []

        results: list[ArchiveResult] = []
        total = len(item_list)

        for index, item_path in enumerate(item_list, start=1):
            item_name = Path(item_path).name
            logger.info(f"[{index}/{total}] 正在处理: {item_name}")

            result = handler(item_path)  # 单项任务的具体执行逻辑由调用方提供
            results.append(result)

        if results:  # 没有待处理任务时不输出空的汇总信息
            self.summary(results)

        return results
