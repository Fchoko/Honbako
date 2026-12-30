import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Sequence

from PySide6.QtCore import QObject
from cdfuc import PathFuc

from app.workers.archive_base_worker import ArchiveBaseWorker
from common import config, logger
from engines.archive import ArchiveResult, Compressor
from services import ProcessIoPoller


@dataclass(slots=True)
class ArchiveCompressParams:
    """压缩任务输入参数配置实体"""

    sources: list[str]  # 待压缩的目标路径列表（支持单文件、目录或混合输入）
    output_dir: str = ""  # 目标输出目录；为空时默认生成在各源目标同级目录
    engine: Literal["direct", "children", "leaf"] = "children"  # 源路径检索引擎策略
    archive: Literal["7z", "zip", "tar"] = "7z"  # 目标归档格式
    level: int = 9  # 压缩等级 (0-9)
    password: str = ""  # 压缩保护密码
    root: bool = False  # 是否在压缩包内保留根目录自身
    delete: bool = False  # 压缩成功后是否自动删除源目标
    volume: str = ""  # 分卷大小（如 "100M", "1G"，为空时不分卷）
    exclude: list[str] = field(default_factory=list)  # 排除的文件扩展名列表

    test: bool = True  # 是否在压缩完成后自动测试归档文件完整性
    clean_before: bool = False  # 压缩前是否自动清理非指定媒体文件
    tag_folder: bool = False  # 压缩前是否对目录执行媒体数量与大小统计并重命名打标
    skip_files: bool = False  # 按子项压缩时是否跳过文件
    allow_types: Sequence[str] | Literal["image", "video", "media"] | None = "media"  # 叶子模式格式白名单
    ignore: tuple[str, ...] = ("thumbs.db", "desktop.ini", ".ds_store")  # 叶子检索忽略项
    fast: bool = False  # 格式识别时是否仅依据后缀快速判断


class ArchiveCompressWorker(ArchiveBaseWorker):
    """
    异步压缩编排工作线程。

    基于 BaseArchiveWorker 的统一任务生命周期，实现压缩任务专属的源目标检索、目录前置处理、输出目录解析、数据量估算、单项压缩、完整性测试以及批次结果汇总。
    """

    def __init__(
            self,
            params: ArchiveCompressParams,
            parent: QObject | None = None,
            engine_name: Literal["bz", "7z"] | None = None,
    ) -> None:
        """
        初始化压缩工作线程。

        :param params: 压缩任务参数配置实体
        :param parent: 父级 Qt 对象指针，默认为 None
        """
        super().__init__(parent=parent)

        self.params: ArchiveCompressParams = params

        self._engine_name: Literal["bz", "7z"] = engine_name or getattr(
            config.settings, "general_archive_engine", "bz",
        )
        self.compressor: Compressor | None = None  # 引擎可用性检查可能调用外部程序，延迟到工作线程内初始化

    def run(self) -> None:
        """
        在线程中初始化归档引擎，避免界面线程等待外部引擎检查。
        """
        try:
            self.compressor = Compressor(engine=self._engine_name)
        except Exception as error:
            logger.error(f"初始化压缩引擎失败：{error}")
            self.STAGE_FAILED.emit(f"初始化压缩引擎失败：{error}")
            self.TASK_FINISHED.emit([])
            return

        super().run()

    @staticmethod
    def get_stages() -> tuple[str, ...]:
        """
        获取压缩任务的阶段定义列表（标准的 4 个阶段）。

        :return: 阶段名称元组
        """
        return "扫描源项", "业务预处理", "执行压缩", "校验收尾"

    def get_action_verb(self) -> str:
        """
        获取当前任务的动作名称。

        :return: 压缩动作名称
        """
        return "压缩"

    # ============================== 核心业务钩子实现 ==============================

    def collect_targets(self) -> list[str]:
        """
        根据配置的检索模式收集待压缩源目标。

        支持三种源目标检索方式：
            - "direct"：仅处理用户指定的直接路径；
            - "children"：展开指定目录的直接子项；
            - "leaf"：递归搜索符合条件的叶子目录。

        :return: 待压缩源目标路径列表
        """
        match self.params.engine:
            case "children":
                return self.compressor.collect_children(self.params.sources, skip_files=self.params.skip_files)
            case "leaf":
                return self.compressor.collect_leaf(
                    path=self.params.sources,
                    allow_types=self.params.allow_types,
                    ignore=list(self.params.ignore),
                    fast=self.params.fast,
                )
            case _:  # direct 同时作为默认分支，避免异常配置导致任务无法启动
                return self.compressor.collect_direct(self.params.sources)

    def preprocess_targets(self, targets: list[str]) -> list[str]:
        """
        执行压缩前的目录业务预处理。

        根据任务配置，对目录目标执行以下可选操作：
            - 1. "clean_before"：清理目录中的非媒体文件；
            - 2. "tag_folder"：根据媒体内容对目录执行打标或重命名。

        若某项目录在预处理中发生异常或失败，将被安全捕获并从压缩引擎队列中剔除。

        :param targets: 阶段 1 收集得到的待压缩目标列表
        :return: 完成前置处理后的实际压缩目标列表
        """
        needs_preprocess = self.params.clean_before or self.params.tag_folder
        total = len(targets)

        if not needs_preprocess:
            self.STAGE_CHANGED.emit(1, "未配置前置处理规则，直接跳过", 100, 0, total)
            return targets

        self.STAGE_CHANGED.emit(1, "正在执行目录内容清洗或媒体打标...", -1, 0, total)
        prepared: list[str] = []

        for index, src in enumerate(targets, start=1):
            if self._is_cancelled:
                break

            current_p = Path(src)
            try:
                if current_p.is_dir():  # 文件目标不需要执行目录级清洗和媒体打标
                    if self.params.clean_before:
                        deleted = self.compressor.clean_nonmedia(
                            folder=current_p,
                            allow_mode="media",
                            deep=True,
                            fast=self.params.fast,
                        )
                        if deleted:
                            logger.info(f"[{index}/{total}] 已清理冗余文件 {len(deleted)} 项: {current_p.name}")

                    if self._is_cancelled:
                        break

                    if self.params.tag_folder:
                        new_path_str = self.compressor.tag_media(
                            path=current_p,
                            fast=self.params.fast,
                        )  # tag_media() 可能返回新的目录路径，因此后续压缩必须使用更新后的路径
                        current_p = Path(new_path_str)

                prepared.append(str(current_p))  # 预处理成功的目标正常加入压缩清单

            except Exception as error:  # 隔离异常：单项预处理失败时记录错误日志，并从压缩队列中安全剔除该目标
                logger.error(f"[{index}/{total}] 目标预处理失败，已从压缩队列中安全剔除 '{current_p.name}': {error}")
                continue

        if self._is_cancelled:  # 如果用户在最后一个目标处理过程中取消任务，prepared 中只保留已经完成前置处理的目标，不再伪装成全部 total 项均已处理
            self.STAGE_CHANGED.emit(1, f"前置处理已取消，已完成 {len(prepared)} 项", 100, len(prepared), total)
        else:
            self.STAGE_CHANGED.emit(1, f"业务预处理完成：有效压缩目标 {len(prepared)}/{total} 项", 100, 0, total)

        return prepared

    def resolve_output_dir(self, item_path: Path) -> Path:
        """
        解析当前压缩任务的目标输出目录。

        当用户指定统一输出目录时使用该目录；否则默认输出到当前源目标所在目录。指定目录不存在时自动创建。

        :param item_path: 当前待压缩源目标路径
        :return: 当前任务对应的输出目录路径
        """
        if self.params.output_dir:
            dest = Path(self.params.output_dir).resolve()
            dest.mkdir(parents=True, exist_ok=True)
            return dest

        return item_path.parent.resolve()

    def estimate_item_size(self, item_path: Path) -> int:
        """
        估算当前压缩任务的输入数据总量。

        文件目标直接使用文件大小；目录目标递归遍历其全部文件，累计文件总字节数。该结果主要作为 ProcessIoPoller 的进度计算参考。

        :param item_path: 当前待压缩源目标路径
        :return: 当前任务预估数据量，单位为字节
        """
        try:
            if item_path.is_file():
                return max(1, item_path.stat().st_size)

            total_size = 0
            for root, directories, files in os.walk(item_path, followlinks=False):
                if self._is_cancelled:
                    return 1

                directories[:] = [name for name in directories if not (Path(root) / name).is_symlink()]
                for name in files:
                    if self._is_cancelled:
                        return 1
                    try:
                        total_size += (Path(root) / name).stat().st_size
                    except OSError:
                        continue

            return max(1, total_size)

        except OSError:  # 异常兜底，防止总量参数出现 0
            return 1

    def create_item_poller(self, item_path: Path, expected_bytes: int) -> ProcessIoPoller | None:
        """
        创建当前压缩任务专属的进程级 I/O 轮询器。

        压缩模式采用 mode="read"，用于追踪压缩引擎从磁盘读取源文件的真实吞吐量。

        :param item_path: 当前处理目标路径
        :param expected_bytes: 预期总字节数
        :return: 实例化后的 ProcessIoPoller 对象
        """
        return ProcessIoPoller(
            expected_total_bytes=expected_bytes,
            engine_name=self._engine_name,
            mode="read",  # 压缩追踪磁盘读取量
            interval_ms=200,
        )

    def execute_single_target(self, item_path: Path, index: int = 1, total: int = 1) -> ArchiveResult:
        """
        执行单个源目标的压缩任务。

        将当前任务参数转换为 Compressor.compress() 所需参数，具体归档创建及压缩后的源文件清理由 Compressor 负责。

        :param item_path: 当前待压缩源目标路径
        :param index: 当前项序号
        :param total: 总项数
        :return: 当前压缩任务的执行结果
        """
        target_output_dir = str(self.resolve_output_dir(item_path))
        archive_base = item_path.stem if item_path.is_file() else item_path.name
        expected_archive = Path(target_output_dir) / f"{archive_base}.{self.params.archive.lower()}"
        previous_archives = set(self.compressor.arch.detect(expected_archive))

        result = self.compressor.compress(  # 1. 执行底层压缩操作
            source=item_path,
            output=target_output_dir,
            password=self.params.password,
            level=self.params.level,
            root=self.params.root,
            delete=self.params.delete,
            volume=self.params.volume,
            exclude=self.params.exclude,
            archive=self.params.archive,
        )

        if self._is_cancelled:
            if not result.created:  # 仅清理中断压缩产生的半成品卷；完整创建的归档即使取消后续校验也予以保留
                current_archives = set(self.compressor.arch.detect(expected_archive))
                for archive_path in current_archives - previous_archives:
                    try:
                        Path(archive_path).unlink(missing_ok=True)
                    except OSError as error:
                        logger.warning(f"清理取消任务留下的半成品归档失败：{archive_path} ({error})")
            return ArchiveResult(
                source=str(item_path),
                success=False,
                target=str(expected_archive),
                error="任务已取消",
            )

        return self._test_compressed_target(result, index, total)  # 2. 传递序号与总数执行即时归档完整性测试

    def _test_compressed_target(self, result: ArchiveResult, index: int = 1, total: int = 1) -> ArchiveResult:
        """
        对已生成的归档文件进行即时完整性测试。

        若用户未开启测试、或压缩本身失败、或目标路径无效，则直接跳过；
        测试失败或发生异常时，会将 result 的状态修正为失败并记录对应的错误信息。

        :param result: 当前单项压缩任务的执行结果
        :param index: 当前项序号
        :param total: 总项数
        :return: 经过测试校验更新后的最终归档结果实体
        """
        if not self.params.test or not result.success or not result.target:
            return result

        targets = result.target if isinstance(result.target, list) else [result.target]  # 可能是单个路径字符串，也可能是分卷文件列表
        primary_target = targets[0] if targets else None

        if not primary_target:
            return result

        target_p = Path(primary_target)
        if not target_p.exists():
            logger.warning(f" [测试跳过] 归档文件不存在: {target_p.name}")
            return result

        self.STAGE_CHANGED.emit(2, f"正在测试归档完整性: {target_p.name}...", 99, index - 1, total)

        logger.info(f"正在即时测试归档完整性: {target_p.name}...")
        try:
            test_result = self.compressor.test(target_p, password=self.params.password)
            if test_result.success:
                logger.info(f" [测试通过] 归档完整性校验成功: {target_p.name}")
            else:
                logger.error(f" [测试失败] 归档完整性校验未通过 ({test_result.error}): {target_p.name}")
                result.success = False
                result.error = f"完整性测试失败: {test_result.error}"
        except Exception as e:
            logger.error(f" [测试异常] {target_p.name}: {e}")
            result.success = False
            result.error = f"完整性测试异常: {e}"

        return result

    def on_item_finished(self, result: ArchiveResult, item_name: str) -> None:
        """
        在完整性测试完成后处理源目录清理。

        仅清理本次新建且最终校验成功的归档对应源文件；复用已有归档或校验失败时保留源数据。
        """
        if result.success and result.created and self.params.delete:
            source = Path(result.source)
            if not PathFuc.utility.delete(source, explorer=True):
                logger.warning(f"归档已成功，但源目标未能移入回收站: {source}")

        super().on_item_finished(result, item_name)

    def execute_summary(self, results: list[ArchiveResult]) -> None:
        """
        执行当前压缩批次的统计汇总。

        将 BaseArchiveWorker 收集到的单项执行结果交由 Compressor 输出统一的成功、失败及耗时统计。

        :param results: 当前批次已经完成的压缩任务结果
        """
        self.compressor.summary(results)
