import re
from pathlib import Path
from typing import Literal, Sequence

from cdfuc import ArchFuc, PathFuc, TimeFuc, check_path

from common import logger
from engines.archive.archiver import ArchiveBase, ArchiveResult


class Compressor(ArchiveBase):
    """
    归档压缩核心引擎。

    提供源目标检索（直接目标/展开子项/叶子目录）、单项压缩、完整性测试以及批处理调度能力。
    """

    OPERATION = "Compress"  # 用于批处理汇总日志中的操作名称

    _TAG_PATTERN = re.compile(r"\s*\[\d+[PV].*?]$")

    def __init__(self, engine: Literal["bz", "7z"] = "bz") -> None:
        """
        初始化压缩引擎。

        :param engine: 底层采用的归档引擎 ('bz' 或 '7z')
        """
        self.arch = ArchFuc(engine=engine)

    # ============================== 路径检索引擎 ==============================

    @staticmethod
    def collect_direct(path: str | Path | list[str] | list[Path]) -> list[str]:
        """
        仅收集并校验所给的直接路径（无论文件或文件夹）。

        采用自底向上深度优先排序规则：优先返回层级更深的子路径/子文件，最后返回顶层父级目录。
        防止在开启“完成后删除源文件”时父级被先删导致子项任务失效。

        :param path: 单个路径或路径列表
        :return: 深度逆序排重后的有效源路径列表
        """
        input_paths = [path] if isinstance(path, (str, Path)) else path
        direct_sources: set[Path] = set()

        for item in input_paths:
            if not (p := check_path(item, target="any", error="warn")):
                continue
            direct_sources.add(Path(p).resolve())

        sorted_paths = sorted(
            direct_sources, key=lambda r: (-len(r.parts), str(r)),
        )  # 核心排序：优先比较路径深度（降序），层级相同时按字符升序

        return [str(p) for p in sorted_paths]

    def collect_children(self, path: str | Path | list[str] | list[Path], skip_files: bool = False) -> list[str]:
        """
        展开收集所给目录下的全部直接子项（包含直接子文件与子文件夹）。

        若传入文件路径，则退化为单文件保留。
        结果同样采用自底向上排序规则。

        :param path: 单个路径或路径列表
        :param skip_files: 是否跳过直接子文件，仅收集子目录
        :return: 深度逆序排重后的直接子项路径列表
        """
        sources = self.collect_direct(path)
        child_sources: set[Path] = set()

        for item in sources:
            p = Path(item)
            if p.is_file():
                if not skip_files:  # 如果开启了跳过文件，则直接跳过根层级的文件
                    child_sources.add(p)
                continue

            walk_res = PathFuc.folder.walk(p, deep=False)
            if not skip_files:  # 如果未开启跳过文件，则同时收集直接子文件
                for f in walk_res.files:
                    child_sources.add(Path(f).resolve())
            for d in walk_res.dirs:  # 始终收集直接子目录
                child_sources.add(Path(d).resolve())

        sorted_paths = sorted(
            child_sources, key=lambda r: (-len(r.parts), str(r)),
        )

        return [str(p) for p in sorted_paths]

    def collect_leaf(
            self,
            path: str | Path | list[str] | list[Path],
            allow_types: Sequence[str] | Literal["image", "video", "media"] | None = None,
            ignore: str | Sequence[str] = (),
            fast: bool = False,
    ) -> list[str]:
        """
        深度递归搜索所给目录下的所有末级叶子目录。

        结果采用自底向上深度优先排序规则。

        :param path: 单个路径或路径列表
        :param allow_types: 格式约束过滤器：
                            - None: 不限格式，只要是叶子目录即可；
                            - "image": 必须包含图片文件；
                            - "video": 必须包含视频文件；
                            - "media": 必须包含图片或视频文件；
                            - 序列列表 (如 ['jpg', 'mp4', 'pdf']): 自定义限定扩展名
        :param ignore: 忽略的文件名或列表（如 "thumbs.db", "desktop.ini", ".ds_store"）
        :param fast: 是否启用扩展名快速匹配模式；为 False 时通过二进制文件头嗅探
        :return: 深度逆序排重后的叶子目录路径列表
        """
        sources = self.collect_direct(path)  # 统一执行路径校验、规范化和排重，后续仅处理有效路径
        leaf_dirs: set[Path] = set()

        # -------------------- 1. 过滤父子嵌套根路径 --------------------

        valid_roots: list[Path] = []  # 输入路径可能同时包含父目录和其子目录；仅保留最外层根目录，避免同一目录树被重复递归扫描
        for s in sorted(
                (Path(r).resolve() for r in sources if Path(r).is_dir()),
                key=lambda p: len(p.parts)
        ):
            if not any(root in s.parents for root in valid_roots):
                valid_roots.append(s)

        all_dirs = {
            Path(d).resolve()
            for root in valid_roots
            for d in [root] + PathFuc.folder.walk(root, deep=True).dirs
        }  # 构建全量候选目录集合：将根目录本身与下属所有深层子目录合并，防止漏判根目录自身即叶子目录的场景

        # -------------------- 2. 映射允许文件类型 --------------------

        match allow_types:
            case "image":  # 映射内置图片扩展名元组
                custom_allow = PathFuc.file.IMAGE_EXTS
            case "video":  # 映射内置视频扩展名元组
                custom_allow = PathFuc.file.VIDEO_EXTS
            case "media":  # 组合图视扩展名支持混编
                custom_allow = PathFuc.file.IMAGE_EXTS | PathFuc.file.VIDEO_EXTS
            case list() | tuple() | set():  # 清洗用户自定义白名单后缀
                custom_allow = tuple(str(ext).lower().lstrip(".") for ext in allow_types)
            case _:  # None 或其他未显式指定的类型默认不设格式限制
                custom_allow = None

        # -------------------- 3. 判断候选目录是否为叶子目录 --------------------

        for folder in all_dirs:
            if PathFuc.folder.is_leaf(
                    folder,
                    allow=custom_allow,
                    ignore=ignore,
                    fast=fast,
            ):  # 执行结构与格式双重校验
                leaf_dirs.add(folder)

        # -------------------- 4. 自底向上深度优先排序 --------------------

        sorted_paths = sorted(
            leaf_dirs, key=lambda r: (-len(r.parts), str(r)),
        )

        return [str(p) for p in sorted_paths]

    # ============================== 清理与重命名工具 ==============================

    @classmethod
    def clean_nonmedia(
            cls,
            folder: str | Path,
            allow_mode: Literal["image", "video", "media"] = "media",
            deep: bool = False,
            fast: bool = False,
    ) -> list[str]:
        """
        清理目录中非指定媒体类型的文件（安全移入回收站）。

        若检测到目录中存在归档文件，会立即放弃清理，避免误伤现有压缩卷。

        :param folder: 待清理的目标文件夹
        :param allow_mode: 允许保留的媒体类型
        :param deep: 是否递归子目录执行清理
        :param fast: 嗅探时是否仅依靠后缀快速判断
        :return: 成功移入回收站的文件路径列表
        """
        folder_path = Path(folder)
        if not folder_path.is_dir():
            return []

        walk_res = PathFuc.folder.walk(folder_path, deep=deep)

        if any(PathFuc.file.is_archive(f, fast=fast) for f in walk_res.files):
            logger.warning(f"目录包含归档文件，已触发安全熔断中断清理: {folder_path}")
            return []

        deleted_files: list[str] = []

        for file in walk_res.files:
            file_path = Path(file)
            is_valid = False

            match allow_mode:
                case "image":
                    is_valid = PathFuc.file.is_image(file_path, fast=fast)
                case "video":
                    is_valid = PathFuc.file.is_video(file_path, fast=fast)
                case "media":
                    is_valid = (
                            PathFuc.file.is_image(file_path, fast=fast)
                            or PathFuc.file.is_video(file_path, fast=fast)
                    )

            if not is_valid:
                if PathFuc.utility.delete(file_path, explorer=True):
                    deleted_files.append(file)

        return deleted_files

    def tag_media(self, path: str | Path, fast: bool = False) -> str:
        """
        统计目录内图片与视频数量及总大小，并重命名追加标记后缀。

        生成格式示例：
            - 纯图片: '作品名 [19P19.69MB]'；
            - 纯视频: '作品名 [4V89MB]'；
            - 图视混编: '作品名 [12P3V99MB]'。

        :param path: 目标文件夹路径
        :param fast: 媒体类型判定时是否仅依据后缀
        :return: 重命名后的物理路径（无需重命名或失败时返回原路径）
        """
        if not (p := check_path(path, target="dir", error="ignore")):  # 校验目录有效性
            return str(path)

        walk_res = PathFuc.folder.walk(p, deep=True, stat=True)  # 一次性采集路径与大小
        if not walk_res.files:  # 目录内无任何文件时直接返回
            return str(path)

        p_count = 0
        v_count = 0
        media_bytes = 0
        sizes_map = walk_res.sizes or {}

        # -------------------- 1. 仅统计匹配到的有效媒体文件 --------------------

        for file in walk_res.files:
            if PathFuc.file.is_image(file, fast=fast):
                p_count += 1
                media_bytes += sizes_map.get(file, 0)
            elif PathFuc.file.is_video(file, fast=fast):
                v_count += 1
                media_bytes += sizes_map.get(file, 0)

        if p_count == 0 and v_count == 0:  # 目录下若无任何图片或视频，放弃重命名
            return str(path)

        # -------------------- 2. 拼接标记后缀 --------------------

        count_str = ""
        match (p_count > 0, v_count > 0):
            case (True, True):
                count_str = f"{p_count}P{v_count}V"
            case (True, False):
                count_str = f"{p_count}P"
            case _:
                count_str = f"{v_count}V"

        size_str = PathFuc.utility.convert(media_bytes)
        tag_suffix = f" [{count_str}{size_str}]"

        # -------------------- 3. 清理既有标签并执行重命名 --------------------

        clean_name = self._TAG_PATTERN.sub("", p.name)
        new_name = f"{clean_name}{tag_suffix}"

        if new_name == p.name:
            return str(path)

        new_path = p.with_name(new_name)

        p.rename(new_path)
        return str(new_path)

    # ============================== 压缩执行与校验调度 ==============================

    def compress(
            self,
            source: str | Path,
            output: str | Path = "",
            password: str | None = None,
            level: int = 9,
            root: bool = False,
            delete: bool = False,
            volume: str = "",
            exclude: Sequence[str] = (),
            archive: Literal["7z", "zip", "tar"] = "7z",
    ) -> ArchiveResult:
        """
        压缩单个源目标（文件或目录）。

        :param source: 待压缩的源文件或文件夹路径
        :param output: 目标输出目录或具体压缩包路径；留空时默认在源目标同级生成
        :param password: 压缩加密密码
        :param level: 压缩等级 (0-9)
        :param root: 是否在压缩包内包含根目录
        :param delete: 压缩成功后是否自动删除源目标
        :param volume: 分卷大小（如 "100M", "1G"）
        :param exclude: 排除的文件扩展名序列
        :param archive: 压缩文件格式 ("7z" 或 "zip")
        :return: 任务单项执行结果实体
        """
        start, _ = TimeFuc.measure_runtime()
        password = password if password else ""

        # -------------------- 1. 校验源路径 --------------------

        if not (p := check_path(source, target="any", error="ignore")):
            _, elapsed = TimeFuc.measure_runtime(start)

            return ArchiveResult(
                source=str(source),
                success=False,
                target=str(output) if output else "",
                elapsed=elapsed,
                error="源目标路径不存在或无法访问",
            )

        # -------------------- 2. 规范化输出归档路径 --------------------

        target_parent = Path(output).resolve() if output else p.parent  # 确定归档所在的父目录
        target_parent.mkdir(parents=True, exist_ok=True)
        target_archive = target_parent / (p.stem if p.is_file() else p.name)
        expected_archive = target_archive.with_suffix(f".{archive.lower()}")

        existing_archives = self.arch.detect(expected_archive)
        if existing_archives or expected_archive.exists():
            _, elapsed = TimeFuc.measure_runtime(start)
            return ArchiveResult(
                source=str(p),
                success=False,
                target=existing_archives or str(expected_archive),
                elapsed=elapsed,
                error="目标归档已存在，本次未执行压缩；源文件已保留",
                created=False,
            )

        # -------------------- 3. 执行底层归档操作 --------------------

        archives = self.arch.compress(
            source=source,
            output=target_archive,
            password=password,
            level=level,
            include_root=root,
            delete_source=False,  # 源文件必须等完整性测试通过后再由工作线程清理
            volume_size=volume,
            exclude_types=exclude,
            archive_format=archive,
        )

        _, elapsed = TimeFuc.measure_runtime(start)

        # -------------------- 4. 组装结果 --------------------

        if archives:
            target_paths = [str(p) for p in archives] if isinstance(archives, list) else str(archives)
            return ArchiveResult(
                source=str(source),
                success=True,
                target=target_paths,
                password=password,
                elapsed=elapsed,
            )

        return ArchiveResult(
            source=str(source),
            success=False,
            target=str(target_archive),
            password=password,
            elapsed=elapsed,
            error="底核归档压缩执行失败",
        )

    def test(self, archive: str | Path, password: str = "") -> ArchiveResult:
        """
        测试单个压缩包文件的完整性及密码有效性。

        :param archive: 压缩包文件路径
        :param password: 解密密码
        :return: 任务单项执行结果实体
        """
        start, _ = TimeFuc.measure_runtime()
        password = password if password else ""

        if not (p := check_path(archive, target="file", error="ignore")):
            _, elapsed = TimeFuc.measure_runtime(start)
            return ArchiveResult(
                source=str(archive),
                success=False,
                elapsed=elapsed,
                error="归档文件不存在或无法访问",
            )

        success = self.arch.test(p, password=password)
        _, elapsed = TimeFuc.measure_runtime(start)

        return ArchiveResult(
            source=str(p),
            success=success,
            password=password,
            elapsed=elapsed,
            error="" if success else "归档完整性校验失败或密码错误",
        )

    def launch(
            self,
            path: str | Path | list[str] | list[Path],
            output: str | Path = "",
            engine: Literal["direct", "children", "leaf"] = "children",
            password: str = "",
            level: int = 9,
            root: bool = False,
            delete: bool = False,
            volume: str = "",
            exclude: Sequence[str] = (),
            archive: Literal["7z", "zip"] = "7z",
    ) -> list[ArchiveResult]:
        """
        批量压缩通用执行入口。

        根据策略收集目标路径并依次执行压缩任务。

        :param path: 单个路径或路径列表
        :param output: 统一目标输出目录
        :param engine: 路径检索策略 ("direct", "children", "leaf")
        :param password: 压缩加密密码
        :param level: 压缩等级 (0-9)
        :param root: 是否包含根目录
        :param delete: 压缩成功后是否删除源文件
        :param volume: 分卷大小
        :param exclude: 排除扩展名
        :param archive: 压缩格式
        :return: 所有任务执行结果列表
        """
        match engine:
            case "children":
                sources = self.collect_children(path)
            case "leaf":
                sources = self.collect_leaf(path)
            case _:
                sources = self.collect_direct(path)

        return self.run_batch(
            items=sources,
            handler=lambda src: self.compress(
                source=src,
                output=output,
                password=password,
                level=level,
                root=root,
                delete=delete,
                volume=volume,
                exclude=exclude,
                archive=archive,
            ),
        )
