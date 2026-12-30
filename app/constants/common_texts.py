from qfluentwidgets import Theme


class ThemeConstants:
    """全局主题配置与枚举映射定义"""

    CONFIG_TO_THEME: dict[str, Theme] = {
        "Light": Theme.LIGHT,
        "Dark": Theme.DARK,
        "Auto": Theme.AUTO,
        "Image": Theme.LIGHT,
    }  # 集中管理主题模式映射，避免多处视图重复声明


class LogCardText:
    """日志卡片文案常量"""

    TITLE: str = "执行日志"  # 卡片顶部主标题
    TIP_ENABLE_AUTO_SCROLL: str = "开启自动滚屏"  # 悬停提示：未开启时
    TIP_DISABLE_AUTO_SCROLL: str = "暂停自动滚屏"  # 悬停提示：已开启时
    TIP_CLEAR_LOG: str = "清空当前日志"  # 悬停提示：清空按钮


class MainWindowText:
    """主窗口及通用导航文案常量"""

    WINDOW_TITLE: str = "Honbako"  # 主窗口标题栏文本
    NAV_ARCHIVE: str = "归档处理"  # 导航项：归档处理
    NAV_DOUJIN: str = "同人书库"  # 导航项：同人书库
    NAV_PASSWORD: str = "密码管理"  # 导航项：密码本管理
    NAV_LOG: str = "执行日志"  # 导航项：执行日志控制台
    NAV_SETTINGS: str = "全局设置"  # 导航项：全局设置

    # 动态悬停提示语
    TOOLTIP_SHOW_LOG: str = "弹出执行日志控制台"  # 日志按钮未开启时悬停提示
    TOOLTIP_HIDE_LOG: str = "收起执行日志控制台"  # 日志按钮已开启时悬停提示

    PLACEHOLDER_HINT: str = "该功能正在迭代中，归档引擎稳定后接入..."  # 占位页面提示语


class MultiStageProgressCardText:
    """多阶段通用进度卡片文案常量"""

    # 标签
    LABEL_BATCH_TITLE: str = "总体进度"  # 宏观批次主轨道标签标题
    LABEL_DETAIL_TITLE: str = "当前细节"  # 当前任务步骤进度标签标题

    # 状态
    STATUS_READY: str = "就绪"  # 卡片初始未运行状态
    STATUS_INITIALIZING: str = "正在准备任务..."  # 任务启动阶段状态
    STATUS_ALL_FINISHED: str = "全部完成"  # 任务正常完成状态
    STATUS_FAILED_PREFIX: str = " [中止] {error}"  # 任务异常中止状态
    DEFAULT_FAIL_MSG: str = "任务处理异常中止"  # 默认异常原因描述
    STATUS_ERROR_PCT: str = "Err"  # 异常状态下的百分比占位符
    STATUS_CANCELED_PCT: str = "取消"  # 主动取消后的进度占位符

    # 格式
    BATCH_STAT_FORMAT: str = "{current} / {total} 项"  # 总体任务计数格式
    DETAIL_PCT_FORMAT: str = "{percent}%"  # 当前步骤百分比格式
    PLACEHOLDER_PCT: str = "--%"  # 不确定进度时的占位符
