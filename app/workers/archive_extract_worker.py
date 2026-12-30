from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PySide6.QtCore import QObject

from app.workers.archive_base_worker import ArchiveBaseWorker
from common import config, logger
from engines.archive import ArchiveResult, Extractor
from services import pw_service, ProcessIoPoller


@dataclass(slots=True)
class ArchiveExtractParams:
    """解压任务输入参数配置实体"""

    source_path: str | list[str]  # 待解压的目标路径（支持单个路径或路径列表）
    output_dir: str = ""  # 目标输出目录；为空时默认解压至源目标同级目录
    extraction: Literal["n", "a"] = "n"  # 解压模式："n" 解压至文件名文件夹，"a" 智能解压
    overwrite: Literal["o", "s", "r"] = "r"  # 覆写冲突策略："r" 重命名，"o" 覆盖，"s" 跳过
    delete_source: bool = False  # 解压成功后是否自动删除源目标
    auto_pwd: bool = True  # 是否自动使用密码本中的候选密码进行匹配
    manual_pwd: str = ""  # 本次操作手动指定的优先尝试密码
    engine: str = "collect_archives"  # 目标归档检索引擎（预留策略分发标识）
    deep: bool = True  # 是否深入子目录递归查找归档文件
    force: bool = False  # 是否跳过格式检查，强制尝试解压所有目标


class ArchiveExtractWorker(ArchiveBaseWorker):
    """
    异步解压编排工作线程。

    基于 BaseArchiveWorker 的统一生命周期，负责实现归档检索、候选密码准备、输出目录解析、单项解压以及密码命中记录等解压专属业务逻辑。
    """

    def __init__(
            self,
            params: ArchiveExtractParams,
            parent: QObject | None = None,
            engine_name: Literal["bz", "7z"] | None = None,
    ) -> None:
        """
        初始化解压工作线程。

        :param params: 解压任务参数配置实体
        :param parent: 父级 Qt 对象，默认为 None
        """
        super().__init__(parent=parent)

        self.params: ArchiveExtractParams = params  # 保存本次解压任务参数，供 run() 在线程启动后读取

        self._engine_name: Literal["bz", "7z"] = engine_name or getattr(
            config.settings, "general_archive_engine", "bz",
        )
        self.extractor: Extractor | None = None  # 引擎可用性检查可能调用外部程序，延迟到工作线程内初始化

        self._candidate_passwords: list[str] = []  # 当前批次统一使用的候选密码列表；候选密码只在预处理阶段构建一次，避免每个归档重复读取密码本

    def run(self) -> None:
        """
        在线程中初始化归档引擎，避免界面线程等待外部引擎检查。
        """
        try:
            self.extractor = Extractor(engine=self._engine_name)
        except Exception as error:
            logger.error(f"初始化解压引擎失败：{error}")
            self.STAGE_FAILED.emit(f"初始化解压引擎失败：{error}")
            self.TASK_FINISHED.emit([])
            return

        super().run()

    @staticmethod
    def get_stages() -> tuple[str, ...]:
        """
        获取解压任务的阶段定义列表（共 4 步）。

        :return: 阶段名称元组
        """
        return "扫描文件", "验证密码", "执行解压", "校验收尾"

    def get_action_verb(self) -> str:
        """
        获取当前任务的动作名称。

        :return: 解压动作名称
        """
        return "解压"

    # ============================== 核心业务钩子实现 ==============================

    def collect_targets(self) -> list[str]:
        """
        扫描并收集待解压的归档文件。

        根据用户配置的路径、递归策略及强制处理选项，由 Extractor 完成实际归档检索。

        :return: 待解压归档文件路径列表
        """
        return self.extractor.collect_archives(
            path=self.params.source_path,
            deep=self.params.deep,
            force=self.params.force,
        )

    def preprocess_targets(self, targets: list[str]) -> list[str]:
        """
        准备当前批次的候选密码策略。

        手动指定密码始终优先加入候选列表；启用自动密码匹配后，再按照密码本命中次数由高到低补充历史密码，并自动排除重复项。
        若最终没有任何候选密码，则加入空密码作为无密码归档的默认尝试项。

        :param targets: 阶段 1 检索得到的待解压归档路径列表
        :return: 经过预处理后保持不变的归档路径列表
        """
        self.STAGE_CHANGED.emit(1, "正在整理密码本与候选匹配规则...", -1, 0, len(targets))

        passwords: list[str] = []
        if self.params.manual_pwd:  # 手动密码优先级最高，因此始终放在候选列表首位
            passwords.append(self.params.manual_pwd)

        if self.params.auto_pwd:
            for pwd in pw_service.get(sort_by_hit=True):  # 密码本按照历史命中次数排序，将更可能成功的密码优先尝试
                if pwd not in passwords:
                    passwords.append(pwd)

        if not passwords:  # 没有任何候选密码时，仍保留空密码作为默认尝试项，以支持普通无密码归档
            passwords.append("")

        self._candidate_passwords = passwords
        self.STAGE_CHANGED.emit(1, f"已准备 {len(passwords)} 个候选密码策略", 100, 0, len(targets))

        return targets  # 密码准备不会改变实际归档路径，因此直接返回原目标列表

    def resolve_output_dir(self, item_path: Path) -> Path:
        """
        解析当前归档的目标输出目录。

        当用户指定统一输出目录时使用该目录；否则将内容解压到当前归档所在目录。指定目录不存在时自动创建。

        :param item_path: 当前待解压归档路径
        :return: 当前归档对应的目标输出目录
        """
        if self.params.output_dir:
            dest = Path(self.params.output_dir).resolve()
            dest.mkdir(parents=True, exist_ok=True)
            return dest

        return item_path.parent.resolve()

    def estimate_item_size(self, item_path: Path) -> int:
        """
        以归档文件大小估算解压任务的进度分母。

        不在任务启动前调用外部引擎分析归档，避免大归档的清单扫描延迟取消响应。

        :param item_path: 当前待解压归档路径
        :return: 当前任务预估解压总字节数
        """
        try:
            return max(1, item_path.stat().st_size)
        except OSError:
            return 1

    def create_item_poller(self, item_path: Path, expected_bytes: int) -> ProcessIoPoller | None:
        """
        创建当前解压任务专属的进程级 I/O 轮询器。

        解压模式采用 mode="write"，用于追踪解压引擎向磁盘写入解压数据的真实吞吐量。

        :param item_path: 当前处理目标路径
        :param expected_bytes: 预期总字节数
        :return: 实例化后的 ProcessIoPoller 对象
        """
        return ProcessIoPoller(
            expected_total_bytes=expected_bytes,
            engine_name=self._engine_name,
            mode="write",  # 解压追踪磁盘写入量
            interval_ms=200,
        )

    def execute_single_target(self, item_path: Path, index: int = 1, total: int = 1) -> ArchiveResult:
        """
        执行单个归档文件的解压操作。

        具体解压逻辑由 Extractor 负责，本方法仅负责将当前任务参数转换为底层解压调用参数。

        :param item_path: 当前待解压归档路径
        :param index: 当前项序号
        :param total: 总项数
        :return: 当前归档任务的执行结果
        """
        target_output_dir = str(self.resolve_output_dir(item_path))

        return self.extractor.extract(
            archive=str(item_path),
            output=target_output_dir,
            passwords=self._candidate_passwords,
            extraction=self.params.extraction,
            overwrite=self.params.overwrite,
            delete=self.params.delete_source,
            force=self.params.force,
        )

    def on_item_finished(self, result: ArchiveResult, item_name: str) -> None:
        """
        处理单个归档任务完成后的业务结果。

        解压成功且实际使用密码时，将密码加入密码本并更新其命中次数；无密码归档不写入空字符串密码记录。

        :param result: 当前归档任务执行结果
        :param item_name: 当前归档文件名称
        """
        if result.success:  # 无密码归档的 result.password 通常为空字符串
            auto_record: bool = getattr(config.settings, "general_auto_record_pwd", True)
            if auto_record and result.password and not pw_service.exists(result.password):  # 未收录的新密码：入库
                auto_tag = getattr(config.settings, "general_pwd_default_tag_auto", "auto")
                pw_service.add(result.password, tags=[auto_tag])
            if result.password:
                pw_service.hit(result.password)

            pwd_desc = "已使用密码" if result.password else "<无密码>"
            logger.info(f" [成功] {item_name} ({pwd_desc}, 耗时: {result.elapsed:.2f}s)")
        else:
            logger.error(f" [失败] {item_name} ({result.error})")

    def execute_summary(self, results: list[ArchiveResult]) -> None:
        """
        执行解压批次的统计汇总。

        将基类收集的任务结果交由 Extractor 输出统一的成功、失败及耗时统计信息。

        :param results: 当前批次已经完成的解压任务结果
        """
        self.extractor.summary(results)
