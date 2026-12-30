from dataclasses import dataclass
from typing import Literal


@dataclass
class AppSettings:
    """
    应用程序参数配置模型。
    """

    # ==================== 1. 全局设置 ====================

    # ---------------- 偏好与外观 ----------------
    general_theme: Literal["Light", "Dark", "Auto", "Image"] = "Auto"  # 界面色彩主题
    general_theme_color: str = "#0078D4"  # Fluent 强调色十六进制值
    general_theme_image: str = ""  # 用户选择的界面背景图片路径
    general_theme_image_overlay: int = 30  # 背景图片白色遮罩比例（百分比）

    # ---------------- 运行与性能 ----------------
    general_max_threads: int = 4  # 全局后台线程池并发上限

    # ---------------- 归档与执行 ----------------
    general_archive_engine: Literal["bz", "7z"] = "bz"  # 全局默认归档引擎："bz"(Bandizip), "7z"(7-Zip)
    general_auto_collapse_options: bool = True  # 任务启动时是否自动折叠高级选项面板（释放日志显示高度）
    general_auto_record_pwd: bool = True  # 是否自动收录解压成功的新密码

    # ---------------- 密码与凭据 ----------------
    general_pwd_default_tag_single: str = "manual"  # 单条录入默认标签
    general_pwd_default_tag_batch: str = "batch"  # 批量导入默认标签
    general_pwd_default_tag_auto: str = "auto"  # 自动猜解成功并收录的默认标签（新增）

    # ---------------- 日志与诊断 ----------------
    general_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"  # 日志过滤等级
    general_dedup_time: float = 5.0  # 重复日志抑制窗口（秒）
    general_save_log: bool = True  # 是否保存日志至本地文件
    general_max_history: int = 1000  # UI 首次打开时回放的最近日志数量

    # ==================== 2. 归档工作台设置 ====================

    # ---------------- 界面持久化记忆 ----------------
    archive_last_tab: Literal["extract", "compress"] = "extract"  # 退出前激活标签页："extract" / "compress"
    archive_expand_more: bool = False  # 高级配置与输出抽屉展开状态
    archive_auto_clean: bool = False  # 任务成功后是否自动清理源文件

    # ---------------- 解压策略 ----------------
    archive_extract_auto_pwd: bool = True  # 是否自动遍历密码本
    archive_extract_mode: Literal["n", "a"] = "n"  # 目录策略："n"(包名文件夹), "a"(智能解压)
    archive_extract_overwrite: Literal["r", "o", "s"] = "r"  # 覆盖策略："r"(重命名), "o"(覆盖), "s"(跳过)
    archive_extract_engine: str = "collect_archives"  # 扫描引擎："collect_archives"
    archive_extract_deep: bool = True  # 文件夹输入时是否递归搜索子目录
    archive_extract_force: bool = False  # 是否跳过格式校验强制尝试解压

    # ---------------- 压缩策略 ----------------
    archive_compress_format: Literal["7z", "zip", "tar"] = "7z"  # 生成格式："7z", "zip", "tar"
    archive_compress_level: int = 9  # 压缩级别：0(仅存储) ~ 9(极限压缩)
    archive_compress_include_root: bool = False  # 压缩文件夹时是否保留源目录作为根路径
    archive_compress_volume: str = ""  # 分卷大小设置（如 "100M", "1G"，空为不分卷）
    archive_compress_exclude: str = ""  # 排除扩展名字符串（逗号隔开）
    archive_compress_test: bool = True  # 是否在压缩完成后自动测试归档文件完整性（默认开启）
    archive_compress_tag_media: bool = False  # 是否启用媒体数量与体积统计重命名
    archive_compress_clean_nonmedia: bool = False  # 是否在压缩前清理非媒体文件
    archive_compress_skip_files: bool = False  # 按子项分别压缩时是否跳过文件
    archive_compress_engine: Literal["direct", "children", "leaf"] = "children"  # 检索策略
    archive_compress_leaf_allow: Literal["media", "image", "video", "none"] = "media"  # 叶子模式格式限制
    archive_compress_fast: bool = False  # 媒体类型判定是否仅依靠后缀快速判断

    # ==================== 3. 密码本管理设置 ====================

    # ---------------- 视图持久化与安全显示 ----------------
    password_mask_enabled: bool = False  # 界面是否默认隐藏密码（True: 掩码隐藏, False: 明文显示）
