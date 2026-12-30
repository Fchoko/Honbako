class ArchiveGroupText:
    """归档与执行设置组文案常量"""

    GROUP_TITLE: str = "归档与执行"  # 设置卡片组主标题

    # 默认归档引擎
    CARD_ENGINE_TITLE: str = "默认归档引擎"
    CARD_ENGINE_CONTENT: str = "选择系统默认使用的底层归档处理引擎 (Bandizip / 7-Zip)"
    ENGINE_BZ: str = "Bandizip (bz)"
    ENGINE_7Z: str = "7-Zip (7z)"

    # 任务启动时自动折叠高级选项
    CARD_COLLAPSE_TITLE: str = "任务启动时自动折叠高级选项"
    CARD_COLLAPSE_CONTENT: str = "执行归档任务时自动收起参数配置面板，最大化运行日志区域"

    # 自动收录成功密码
    CARD_RECORD_PWD_TITLE: str = "自动收录成功密码"
    CARD_RECORD_PWD_CONTENT: str = "解压成功后自动将有效密码收录至本地密码本管理中"


class LoggingGroupText:
    """日志与诊断设置组文案常量"""

    GROUP_TITLE: str = "日志与诊断"  # 设置卡片组主标题

    # 日志详细程度
    CARD_LOG_LEVEL_TITLE: str = "日志详细程度"  # 日志级别卡片标题
    CARD_LOG_LEVEL_CONTENT: str = "控制日志输出的详尽程度；开启 DEBUG 级别可记录归档成功项等所有底层调试细节"  # 日志级别卡片描述
    LOG_LEVEL_DEBUG: str = "详细记录 - DEBUG"  # 调试级别显示文案
    LOG_LEVEL_INFO: str = "常规运行 - INFO"  # 常规级别显示文案
    LOG_LEVEL_WARNING: str = "警告信息 - WARNING"  # 警告级别显示文案
    LOG_LEVEL_ERROR: str = "错误捕获 - ERROR"  # 错误级别显示文案
    LOG_LEVEL_CRITICAL: str = "严重故障 - CRITICAL"  # 严重故障级别显示文案

    # 重复日志抑制
    CARD_DEDUP_TIME_TITLE: str = "重复日志抑制时间"  # 去重时间卡片标题
    CARD_DEDUP_TIME_CONTENT: str = "相同内容的日志在此时间窗口内将被静默合并，避免刷屏 (单位: 秒，设为 0 关闭)"  # 去重时间卡片描述

    # 历史日志数量
    CARD_MAX_HISTORY_TITLE: str = "历史日志数量"  # 历史日志数量卡片标题
    CARD_MAX_HISTORY_CONTENT: str = "设置日志窗口打开时回放的最近日志数量"  # 历史日志数量卡片描述

    # 文件落盘
    CARD_SAVE_LOG_TITLE: str = "保存日志到文件"  # 文件落盘卡片标题
    CARD_SAVE_LOG_CONTENT: str = "将运行日志自动输出并持久化记录到本地日志目录"  # 文件落盘卡片描述

    # 打开目录动作
    CARD_OPEN_DIR_TITLE: str = "打开日志存储目录"  # 打开目录卡片标题
    CARD_OPEN_DIR_CONTENT: str = "在系统文件资源管理器中快速定位并查看历史日志文件"  # 打开目录卡片描述
    BTN_OPEN_DIR: str = "打开目录"  # 打开目录按钮文字


class PasswordGroupText:
    """密码本与凭据设置组文案常量"""

    GROUP_TITLE: str = "密码与凭据"  # 设置卡片组主标题

    # 默认分类标签设置
    CARD_DEFAULT_TAG_SINGLE_TITLE: str = "单条录入默认标签"  # 单条录入标签设置卡片标题
    CARD_DEFAULT_TAG_SINGLE_CONTENT: str = "在密码本主界面手动录入单条密码时，预填初始化的分类标签"  # 单条录入标签设置卡片描述
    PLACEHOLDER_DEFAULT_TAG_SINGLE: str = "例如: manual"  # 单条默认标签输入框占位提示

    CARD_DEFAULT_TAG_BATCH_TITLE: str = "批量导入默认标签"  # 批量导入标签设置卡片标题
    CARD_DEFAULT_TAG_BATCH_CONTENT: str = "多行文本批量导入密码时，默认统一附带的分类标签"  # 批量导入标签设置卡片描述
    PLACEHOLDER_DEFAULT_TAG_BATCH: str = "例如: batch"  # 批量默认标签输入框占位提示

    CARD_DEFAULT_TAG_AUTO_TITLE: str = "自动收录默认标签"  # 自动收录标签设置卡片标题
    CARD_DEFAULT_TAG_AUTO_CONTENT: str = "后台通过密码本自动猜解成功并收录新密码时，默认附带的分类标签"  # 自动收录标签设置卡片描述
    PLACEHOLDER_DEFAULT_TAG_AUTO: str = "例如: auto"  # 自动收录默认标签输入框占位提示

    # 重置命中统计
    CARD_RESET_HITS_TITLE: str = "重置密码命中统计"  # 清空统计卡片标题
    CARD_RESET_HITS_CONTENT: str = "清除当前密码本中所有条目的历史成功命中计数，恢复初始优先级排序"  # 清空统计卡片描述
    BTN_RESET_HITS: str = "清空统计"  # 触发清空动作按钮文案

    # 打开目录
    CARD_OPEN_DIR_TITLE: str = "打开密码本存储目录"  # 打开目录卡片标题
    CARD_OPEN_DIR_CONTENT: str = "在系统文件资源管理器中打开 SQLite 密码数据库所在目录"  # 打开目录卡片描述
    BTN_OPEN_DIR: str = "打开目录"  # 打开目录按钮文案

    # 弹窗与反馈
    DIALOG_CONFIRM_TITLE: str = "确认清空命中计数"  # 确认对话框标题
    DIALOG_CONFIRM_CONTENT: str = "该操作将清空当前密码本中全部记录的历史成功命中频次 (计数归零)，是否确认继续?"  # 确认对话框内容
    BTN_DIALOG_CONFIRM: str = "确认清空"  # 确认对话框确定按钮文案
    BTN_DIALOG_CANCEL: str = "取消"  # 确认对话框取消按钮文案
    NOTIFY_RESET_SUCCESS_TITLE: str = "重置成功"  # 成功通知标题
    NOTIFY_RESET_SUCCESS_CONTENT: str = "已成功清空密码本的所有命中统计数据"  # 成功通知内容


class PersonalizationGroupText:
    """个性化设置组文案常量"""

    GROUP_TITLE: str = "主题个性化"  # 设置卡片组主标题

    # 主题模式
    CARD_THEME_TITLE: str = "应用主题"  # 主题卡片标题
    CARD_THEME_CONTENT: str = "调整应用的外观显示模式"  # 主题卡片副标题/描述
    THEME_LIGHT: str = "浅色模式"  # 下拉框选项：浅色
    THEME_DARK: str = "深色模式"  # 下拉框选项：深色
    THEME_AUTO: str = "跟随系统"  # 下拉框选项：自动
    THEME_IMAGE: str = "图片主题"  # 使用自选图片作为界面背景

    # 主题强调色
    CARD_COLOR_TITLE: str = "主题强调色"  # 取色卡片标题
    CARD_COLOR_CONTENT: str = "调整应用的关键强调色与高亮颜色"  # 取色卡片描述

    # 壁纸与遮罩
    CARD_WALLPAPER_TITLE: str = "界面背景图片"  # 壁纸卡片标题
    CARD_WALLPAPER_CONTENT: str = "图片按比例铺满并居中裁切；卡片保留半透明浅色衬底"  # 壁纸默认说明
    BTN_SELECT_WALLPAPER: str = "选择图片"  # 选择壁纸按钮文字
    WALLPAPER_FILE_FILTER: str = "图片文件 (*.png *.jpg *.jpeg *.bmp *.webp)"  # 文件对话框过滤规则
    WALLPAPER_SAVE_FAILED_TITLE: str = "背景图片保存失败"  # 壁纸保存失败提示标题
    CARD_WALLPAPER_OVERLAY_TITLE: str = "背景柔化"  # 遮罩滑块卡片标题
    CARD_WALLPAPER_OVERLAY_CONTENT: str = "增加浅色遮罩可降低图片对文字和图标的干扰"  # 遮罩卡片描述
    WALLPAPER_OVERLAY_FORMAT: str = "白色遮罩：{value}%（数值越高，背景越浅）"  # 遮罩比例说明模板

    # 诊断日志
    ERR_WALLPAPER_NOT_FILE: str = "背景图片不存在或不是文件：{source}"  # 壁纸源文件校验失败异常模板
    ERR_WALLPAPER_COPY_FAILED: str = "无法复制主题图片：{source} -> {target}"  # 复制壁纸至托管目录失败异常文案
    LOG_WALLPAPER_COPY_FAILED: str = "背景图片复制到程序数据目录失败，将继续使用原始路径：{error}"  # 壁纸迁移失败告警模板
    LOG_WALLPAPER_CLEANUP_FAILED: str = "清理旧的程序壁纸失败：{error}"  # 清理旧托管壁纸失败告警模板


class PerformanceGroupText:
    """性能设置组文案常量"""

    GROUP_TITLE: str = "运行与性能"  # 设置卡片组主标题

    # 并发线程
    CARD_THREADS_TITLE: str = "后台任务并发上限"  # 设置可调整并保存，暂不接入任务调度
    CARD_THREADS_CONTENT: str = "此值会保存为程序设置；当前归档任务仍按顺序执行，后续接入调度器时再应用"
    CARD_THREADS_TOOLTIP: str = "此值仅保存为程序配置，任务多线程调度尚未接入"  # 并发线程控件悬停提示


class SettingsViewText:
    """设置界面文本常量"""

    PAGE_TITLE: str = "应用设置"  # 设置页面顶部主标题
