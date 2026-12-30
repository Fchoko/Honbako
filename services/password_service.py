from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from cdfuc import PathFuc, TimeFuc

from common import config, logger


@dataclass
class PasswordSchema:
    """密码字典数据模式，对应 SQLite 中的一条密码记录。"""

    value: str  # 密码文本内容，作为 YAML 中 Passwords 的顶层键
    hit_count: int = 0  # 累计成功命中次数，用于密码优先级排序
    created_at: str = field(default_factory=TimeFuc.current_time)  # 首次录入时间
    updated_at: str = ""  # 最近一次命中或修改时间
    tags: list[str] = field(default_factory=list)  # 密码分类标签

    def record_hit(self) -> None:
        """
        记录一次密码成功命中。

        命中次数加一，并同步更新最近使用时间。
        """
        self.hit_count += 1
        self.updated_at = TimeFuc.current_time()

    def record_reset(self) -> None:
        """
        重置密码命中统计信息。

        保留密码内容、创建时间及标签，仅清除命中次数和最近更新时间。
        """
        self.hit_count = 0
        self.updated_at = ""

    def to_dict(self) -> dict[str, object]:
        """
        将密码信息转换为普通字典。

        :return: 密码信息字典
        """
        data = asdict(self)
        return data

    @classmethod
    def from_dict(cls, value: str, data: dict[str, object]) -> "PasswordSchema":
        """
        从数据库字段构造密码实体。

        :param value: 密码文本
        :param data: 密码元数据字典
        :return: 初始化完成的密码模式对象
        """
        valid_keys = {f.name for f in fields(cls)}
        valid_keys.discard("value")

        filtered_data: dict[str, object] = {
            k: v for k, v in data.items() if k in valid_keys
        }

        raw_tags = filtered_data.get("tags") or []  # 清洗标签数据，规范为干净的字符串列表
        if isinstance(raw_tags, (list, tuple, set)):
            filtered_data["tags"] = [str(t).strip() for t in raw_tags if str(t).strip()]
        else:
            cleaned_str = str(raw_tags).strip()
            filtered_data["tags"] = [cleaned_str] if cleaned_str else []

        return cls(value=value, **filtered_data)


class PasswordService:
    """
    密码本业务服务。

    负责 SQLite 密码记录、标签、命中记录及检索。
    """

    def __init__(self, path: Path | None = None) -> None:
        """
        初始化密码本服务。

        :param path: SQLite 数据库路径；未指定时使用全局配置中的默认路径
        """
        self.path = path or config.DATABASE_FILE
        self.password_map: dict[str, PasswordSchema] = {}  # 使用密码文本作为键，便于快速判断密码是否存在并直接访问其元数据

        self.load()

    # ============================== 数据持久化 ==============================

    def load(self) -> None:
        """
        初始化 SQLite 表并从数据库加载密码记录。
        """
        self.password_map.clear()

        with PathFuc.file.sqlite_transaction(self.path) as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS passwords (
                    value TEXT PRIMARY KEY,
                    hit_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT ''
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS password_tags (
                    password_value TEXT NOT NULL,
                    tag TEXT NOT NULL,
                    PRIMARY KEY (password_value, tag),
                    FOREIGN KEY (password_value) REFERENCES passwords(value) ON DELETE CASCADE
                )
            """)

            records = connection.execute(
                "SELECT value, hit_count, created_at, updated_at FROM passwords"
            ).fetchall()

            tag_rows = connection.execute(
                "SELECT password_value, tag FROM password_tags ORDER BY tag COLLATE NOCASE"
            ).fetchall()

        tags_by_password: dict[str, list[str]] = {}
        for password, tag in tag_rows:
            tags_by_password.setdefault(password, []).append(tag)

        for value, hit_count, created_at, updated_at in records:
            self.password_map[value] = PasswordSchema(
                value=value,
                hit_count=hit_count,
                created_at=created_at,
                updated_at=updated_at,
                tags=tags_by_password.get(value, []),
            )

        if not self.password_map:
            self._init_default()
            self.save()

    def save(self) -> None:
        """
        将内存中的密码记录及标签事务性写入 SQLite。
        """
        with PathFuc.file.sqlite_transaction(self.path) as connection:
            connection.execute("DELETE FROM password_tags")
            connection.execute("DELETE FROM passwords")
            for schema in self.password_map.values():
                connection.execute(
                    "INSERT INTO passwords(value, hit_count, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (schema.value, schema.hit_count, schema.created_at, schema.updated_at),
                )
                connection.executemany(
                    "INSERT INTO password_tags(password_value, tag) VALUES (?, ?)",
                    [(schema.value, tag) for tag in schema.tags],
                )

    # ============================== 密码记录管理 ==============================

    def exists(self, value: str) -> bool:
        """
        判断指定密码是否存在于密码本中。

        :param value: 待检查的密码字符串
        :return: 密码存在返回 True，否则返回 False
        """
        return str(value) in self.password_map

    def add(self, value: str | list[str], tags: list[str] | None = None) -> None:
        """
        添加一个或多个密码记录。

        已存在的密码会直接忽略，不覆盖原有的命中次数、时间和标签信息。
        当传入密码列表时，会逐项添加。

        :param value: 单个密码字符串或密码字符串列表
        :param tags: 新增密码使用的标签列表，默认为空列表
        """
        clean_tags = sorted(
            {s for t in (tags or []) if (s := str(t).strip())},
            key=lambda x: x.lower()
        )  # 严格清洗并去重标签

        if isinstance(value, list):  # 批量添加复用单密码逻辑
            for password in value:
                self.add(password, clean_tags)
            return

        target_val = str(value)
        if self.exists(target_val):
            return

        self.password_map[target_val] = PasswordSchema(
            value=target_val,
            tags=clean_tags.copy(),
        )

        self.save()
        logger.info(f"密码本新增记录 (标签: {clean_tags})")

    def remove(self, value: str) -> None:
        """
        从密码本中删除指定密码。

        :param value: 待删除的密码字符串
        """
        if not self.exists(value):
            return

        self.password_map.pop(value)
        self.save()

        logger.info("已从密码本移除一条记录")

    def update(
            self,
            value: str,
            tags: list[str] | None = None,
            append_tags: str | list[str] | None = None,
            remove_tags: str | list[str] | None = None,
    ) -> bool:
        """
        更新指定密码记录的元数据（支持全量覆写标签、增量追加标签或按名剔除标签）。

        :param value: 目标密码文本
        :param tags: 全量替换的新标签列表（传入时优先采用该列表覆写）
        :param append_tags: 增量追加的单个标签或标签列表
        :param remove_tags: 待剔除的单个标签或标签列表
        :return: 操作成功返回 True，目标密码不存在返回 False
        """
        target_val = str(value)
        if not self.exists(target_val):
            return False

        schema = self.password_map[target_val]

        base = list(tags) if tags is not None else schema.tags.copy()  # 确定基准标签并处理追加项
        if append_tags:
            base.extend([append_tags] if isinstance(append_tags, str) else append_tags)

        rm_set = {
            str(t).strip().lower()
            for t in ([remove_tags] if isinstance(remove_tags, str) else (remove_tags or []))
        }  # 收集待剔除的小写集合

        tag_map = {
            s.lower(): s
            for t in base
            if (s := str(t).strip()) and s.lower() not in rm_set
        }  # 大小写折叠去重、排除剔除项并统一按字母序排序
        schema.tags = sorted(list(tag_map.values()), key=lambda x: x.lower())

        self.save()
        logger.info(f"已更新一条密码记录的标签列表: {schema.tags}")
        return True

    # ============================== 密码检索 ==============================

    def get(self, sort_by_hit: bool = True) -> list[str]:
        """
        获取密码列表。

        :param sort_by_hit: 是否按照累计命中次数降序排列，默认为 True
        :return: 密码文本列表
        """
        schemas = list(self.password_map.values())
        if sort_by_hit:  # 优先返回高频命中的密码，提高自动尝试密码时的命中效率
            schemas.sort(
                key=lambda schema: schema.hit_count, reverse=True,
            )

        return [schema.value for schema in schemas]

    def frequent(self, top_n: int = 8) -> dict[str, int]:
        """
        获取包含密码记录条数最多的标签映射表。

        :param top_n: 返回的标签数量上限
        :return: 有序的 {标准标签名: 记录关联条数} 字典
        """
        if top_n <= 0:
            return {}

        tag_counts: dict[str, int] = {}  # 统一使用小写键进行精确聚合统计
        canonical_names: dict[str, str] = {}  # 记录首次出现的标准大小写展示名

        for schema in self.password_map.values():
            seen_in_schema: set[str] = set()  # 单条密码内的标签去重，防止同一条记录重复计算
            for tag in schema.tags:
                clean = tag.strip()
                lower = clean.lower()
                if clean and lower not in seen_in_schema:
                    seen_in_schema.add(lower)
                    tag_counts[lower] = tag_counts.get(lower, 0) + 1
                    canonical_names.setdefault(lower, clean)

        sorted_lowers = sorted(
            tag_counts.keys(),
            key=lambda k: (-tag_counts[k], k)
        )[:top_n]  # 按照关联条数降序、字典序升序排序

        return {canonical_names[k]: tag_counts[k] for k in sorted_lowers}

    # ============================== 命中统计 ==============================

    def hit(self, value: str) -> None:
        """
        记录一次密码成功命中并立即持久化。

        :param value: 成功匹配的密码文本
        """
        if not self.exists(value):  # 防御未收录或临时输入的外部密码导致 KeyError
            return

        self.password_map[value].record_hit()
        self.save()

        logger.info(f"已更新密码本命中记录 (成功次数: {self.password_map[value].hit_count})")

    def reset(self) -> None:
        """
        重置所有密码统计信息。
        """
        for schema in self.password_map.values():
            schema.record_reset()
        self.save()

        logger.warning("已清空当前密码本全部条目的命中统计计数")

    # ============================== 默认数据 ==============================

    def _init_default(self) -> None:
        """
        初始化密码本的内存默认记录（不自动调用 save，由外部统一保存）。
        """
        self.password_map[""] = PasswordSchema(value="", tags=["common"])
        self.password_map["together"] = PasswordSchema(value="together", tags=["personal"])

    # ============================== 容器接口 ==============================

    def __contains__(self, value: str) -> bool:
        """
        支持使用 "in" 运算符检查密码是否存在。

        :param value: 待检查的密码字符串
        :return: 密码存在返回 True，否则返回 False
        """
        return self.exists(value)

    def __getitem__(self, value: str) -> PasswordSchema:
        """
        支持通过下标直接获取密码元数据。

        :param value: 密码字符串
        :return: 对应的 PasswordSchema 对象
        """
        return self.password_map[value]

    def __len__(self) -> int:
        """
        获取当前密码本中的密码数量。

        :return: 密码记录总数
        """
        return len(self.password_map)

    def __iter__(self):
        """
        支持直接遍历密码列表。

        默认按照密码命中频次降序迭代，可直接用于 for 循环。

        :return: 密码列表的迭代器
        """
        return iter(self.get(sort_by_hit=True))  # 复用统一的密码检索逻辑，确保迭代顺序与 get_passwords() 一致


pw_service: PasswordService = PasswordService()  # 导出供核心层与 UI 层复用的单例
