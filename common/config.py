import sys
from dataclasses import asdict, fields
from pathlib import Path

from cdfuc import LogFuc, PathFuc

from common.schema import AppSettings


def _resolve_root_dir() -> Path:
    """
    解析应用根目录。

    自动适配开发源码态与打包运行态，确保在各种启动方式下都能定位到正确的根目录。

    getattr(sys, 'frozen', False) 常见于 PyInstaller 等冻结打包场景；
    "__compiled__" in globals() 常见于 Nuitka 等编译场景。

    :return: 打包后返回可执行文件所在目录，开发时返回源码根目录
    """
    if getattr(sys, "frozen", False) or "__compiled__" in globals():  # 自动适配开发源码态与 .exe 打包态
        return Path(sys.executable).resolve().parent  # 打包后指向 .exe 所在目录

    return Path(__file__).resolve().parents[1]  # 开发时指向源码根目录


class ConfigManager:
    """全局配置管理器，支持配置持久化读写与环境路径调度"""

    VERSION: str = "26.11.20"  # 当前软件版本
    ROOT_DIR: Path = _resolve_root_dir()  # 源码或打包资源根目录

    # 核心目录路径
    DATA_DIR: Path = ROOT_DIR / "data"  # 数据文件存放目录
    LOG_DIR: Path = ROOT_DIR / "logs"  # 日志文件存放目录

    # 数据文件路径
    SETTING_FILE: Path = DATA_DIR / "setting.yaml"  # 软件配置文件路径
    DATABASE_FILE: Path = DATA_DIR / "database.db"  # 密码薄、社团、作者名称、展会、原作、杂志、语言、标签等信息文件路

    def __init__(self) -> None:
        """
        初始化项目配置。
        """
        self._init_directories()

        self.settings: AppSettings = self.load_settings()

    def _init_directories(self) -> None:
        """
        确保项目所需目录存在。
        """
        for directory in (self.DATA_DIR, self.LOG_DIR):  # 如果目录不存在，则自动创建
            directory.mkdir(parents=True, exist_ok=True)

    def load_settings(self) -> AppSettings:
        """
        从 yaml 加载应用设置，若不存在则创建默认配置。
        """
        try:
            data = PathFuc.file.load_config(self.SETTING_FILE)  # 读取 YAML 配置；不存在时，会返回空字典，可由后续过程补齐键值对
            if not isinstance(data, dict):  # 防御性断言：若格式非键值映射，直接返回默认实例
                raise TypeError("配置文件根节点必须为映射")

            valid_keys = {f.name for f in fields(AppSettings)}  # 基于 dataclass 官方元数据进行字段提取，过滤过期废弃字段
            filtered_data = {k: v for k, v in data.items() if k in valid_keys}
            settings = AppSettings(**filtered_data)

            if set(data.keys()) != valid_keys:  # 检查是否有新字段在本地文件中缺失
                self.save_settings(settings)  # 自动回写补全缺失的新配置项

            return settings

        except (OSError, TypeError, ValueError, AttributeError) as error:  # 配置文件无法读取、配置数据格式错误或参数值无效时，使用默认配置
            LogFuc.warning(f"加载设置文件失败，已重置为默认配置: {error}")
            default_settings = AppSettings()  # 安全降级使用默认配置
            self.save_settings(default_settings)
            return default_settings

    def save_settings(self, settings: AppSettings | None = None) -> None:
        """
        保存应用设置到 yaml。

        :param settings: 待保存的 AppSettings 实例，留空时保存当前内存配置
        """
        if settings is not None:  # 传入新配置时，先更新当前内存中的配置
            self.settings = settings

        PathFuc.file.save_config(
            self.SETTING_FILE,
            data=asdict(self.settings),
            mode="w",
            sort=True,
        )  # 将当前配置序列化并覆盖保存到配置文件

    def update_setting(self, key: str, value: object) -> None:
        """
        更新单个配置项并即时持久化到 yaml。

        :param key: AppSettings 属性名
        :param value: 属性目标值
        """
        valid_keys = {f.name for f in fields(AppSettings)}
        if key in valid_keys:  # 仅允许更新 AppSettings 中已定义的配置项，避免误修改未知属性
            setattr(self.settings, key, value)  # 更新内存中的配置值
            self.save_settings()  # 立即将更新后的配置持久化到 YAML 文件
        else:
            LogFuc.warning(f"[ConfigManager] 尝试更新未知的配置键：{key!r}")


config: ConfigManager = ConfigManager()  # 导出全局单例
