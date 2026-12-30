from pathlib import Path
from typing import Literal

from cdfuc import ArchFuc, PathFuc, TimeFuc, check_path

from common import logger
from engines.archive.archiver import ArchiveBase, ArchiveResult


class Extractor(ArchiveBase):
    """
    归档解压核心引擎。

    提供压缩包扫描识别、分卷归并、候选密码遍历、单项解压以及批处理调度能力。
    """

    OPERATION = "Extract"  # 用于批处理汇总日志中的操作名称

    def __init__(self, engine: Literal["bz", "7z"] = "bz") -> None:
        """
        初始化解压引擎。

        :param engine: 底层采用的归档引擎 ('bz' 或 '7z')
        """
        self.arch = ArchFuc(engine=engine)

    def collect_archives(
            self,
            path: str | Path | list[str] | list[Path],
            deep: bool = False,
            force: bool = False,
    ) -> list[str]:
        """
        检索指定路径下的归档文件。

        支持单个文件、目录或路径列表输入。
        自动识别分卷压缩包并去重，仅保留首卷作为待解压入口。

        :param path: 单个路径或路径列表（支持文件与目录混合）
        :param deep: 当输入为目录时，是否递归深入子目录搜索
        :param force: 是否强制将所有文件视为归档处理（跳过格式嗅探）
        :return: 去重且按字母序排列的归档文件路径列表
        """
        input_paths = [path] if isinstance(path, (str, Path)) else path
        archives: set[str] = set()

        for item in input_paths:
            if not (p := check_path(item, target="any", error="warn")):
                continue

            if p.is_file():  # 单文件直接验证格式后加入（若分卷检测成功则记录首卷）
                if force or PathFuc.file.is_archive(p, fast=False):
                    try:
                        parts = self.arch.detect(p)
                        archives.add(parts[0])
                    except (ValueError, IndexError, OSError):  # 文件格式异常、分卷信息为空或文件访问失败时跳过当前文件
                        archives.add(str(p))
                continue

            files = PathFuc.folder.walk(p, deep=deep).files  # 目录遍历
            for file_path in files:  # 非强制模式下，使用 FileType 识别是否为有效归档
                if not force and not PathFuc.file.is_archive(file_path, fast=False):
                    continue

                try:  # 探测归档分卷结构，仅记录第一卷路径作为任务入口
                    parts = self.arch.detect(file_path)
                    archives.add(parts[0])
                except (ValueError, IndexError, OSError):
                    continue

        return sorted(archives)

    def extract(
            self,
            archive: str | Path,
            output: str | Path = "",
            passwords: list[str] | None = None,
            extraction: Literal["n", "a"] = "n",
            overwrite: Literal["o", "s", "r"] = "r",
            delete: bool = False,
            force: bool = False,
    ) -> ArchiveResult:
        """
        解压单个归档文件。

        按序遍历候选密码列表，直到解压成功或密码耗尽。

        :param archive: 归档文件路径
        :param output: 目标输出目录路径；未指定时默认解压到归档同级目录
        :param passwords: 候选解压密码队列，为 None 或空列表时仅尝试无密码解压
        :param extraction: 解压模式（"n" 为解压至压缩文件名文件夹，"a" 为智能解压至目标文件夹）
        :param overwrite: 覆写冲突策略（"r" 为智能重命名，"o" 为覆盖同名结果，"s" 为跳过解压）
        :param delete: 解压成功后是否自动删除源归档文件
        :param force: 是否强制解压
        :return: 任务单项执行结果实体
        """
        start, _ = TimeFuc.measure_runtime()

        # -------------------- 1. 校验归档文件有效性 --------------------

        if not (p := check_path(archive, target="file", error="ignore")):
            _, elapsed = TimeFuc.measure_runtime(start)
            return ArchiveResult(
                source=str(archive),
                success=False,
                target=str(output) if output else "",
                elapsed=elapsed,
                error="归档源文件不存在或无法访问",
            )

        # -------------------- 2. 规范化输出目录 --------------------

        target_out = Path(output).resolve() if output else p.parent  # 确定归档所在的父目录
        target_out.mkdir(parents=True, exist_ok=True)
        candidates = passwords if passwords else [""]

        # -------------------- 3. 密码遍历与解压调度 --------------------

        for index, pwd in enumerate(candidates, start=1):
            if len(candidates) > 1:
                pwd_label = "已配置密码" if pwd else "<无密码>"
                logger.debug(f"  [{index}/{len(candidates)}] 尝试解压凭据: {pwd_label}")

            if self.arch.extract(
                    archive=str(p),
                    output=target_out,
                    password=pwd,
                    extraction_mode=extraction,
                    overwrite_mode=overwrite,
                    delete_archive=delete,
                    force_extract=force,
            ):
                _, elapsed = TimeFuc.measure_runtime(start)
                return ArchiveResult(
                    source=str(p),
                    success=True,
                    target=str(target_out),
                    password=pwd,
                    elapsed=elapsed,
                )

        _, elapsed = TimeFuc.measure_runtime(start)
        return ArchiveResult(
            source=str(archive),
            success=False,
            target=str(target_out),
            elapsed=elapsed,
            error="无可用匹配密码或归档已损坏",
        )

    def launch(
            self,
            path: str | Path | list[str] | list[Path],
            output: str | Path = "",
            passwords: list[str] | None = None,
            deep: bool = False,
            extraction: Literal['n', 'a'] = 'n',
            overwrite: Literal['o', 's', 'r'] = 'r',
            delete: bool = False,
            force: bool = False,
    ) -> list[ArchiveResult]:
        """
        批量解压入口。

        自动扫描目标路径下所有归档并依次执行解压任务。

        :param path: 单个路径或路径列表（支持文件与目录混合）
        :param output: 统一目标输出目录；为空时默认解压至归档同级目录
        :param passwords: 初始候选密码队列
        :param deep: 是否递归搜索子目录
        :param extraction: 解压模式（"n" 为文件名文件夹，"a" 为智能解压）
        :param overwrite: 覆写冲突策略（"r" 为智能重命名，"o" 为覆盖，"s" 为跳过）
        :param delete: 解压成功后是否删除源归档
        :param force: 是否强制解压
        :return: 所有任务的执行结果列表
        """
        archives = self.collect_archives(path, deep=deep, force=force)
        active_passwords = list(passwords) if passwords else [""]

        return self.run_batch(
            items=archives,
            handler=lambda arc: self.extract(
                archive=arc,
                output=output,
                passwords=active_passwords,
                extraction=extraction,
                overwrite=overwrite,
                delete=delete,
                force=force,
            ),
        )
