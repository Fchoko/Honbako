class ArchiveOptionsCardText:
    """归档配置卡片文案常量"""

    # 控制行与通用设置
    CB_DELETE_SRC: str = "完成后删除源目标"  # 删除源文件勾选框
    PWD_PLACEHOLDER_EXTRACT: str = "指定密码 (可选)"  # 解压模式密码占位符
    PWD_PLACEHOLDER_COMPRESS: str = "设置密码 (可选)"  # 压缩模式密码占位符
    CB_MORE_OPTS: str = "更多选项..."  # 高级折叠抽屉开关
    BTN_ACTION_EXTRACT: str = "开始解压"  # 解压模式主操作按钮
    BTN_ACTION_COMPRESS: str = "开始压缩"  # 压缩模式主操作按钮

    # 导出路径
    DST_PLACEHOLDER: str = "导出目录 (留空默认释放到源目标同级目录)"  # 目标路径占位符
    BTN_SELECT_DST: str = "选择目录"  # 目标路径浏览按钮
    DIALOG_SELECT_DST_TITLE: str = "选择导出目录"  # 目录选择弹窗标题

    # 分组标题
    TITLE_SECTION_GENERAL: str = "通用选项"  # 参数分组标题：常规
    TITLE_SECTION_ENGINE: str = "检索引擎与策略"  # 参数分组标题：引擎

    # 解压模式专属选项
    CB_AUTO_PWD: str = "自动匹配密码本"  # 密码本自动回填开关
    LBL_EXTRACTION: str = "解压模式:"  # 解压目录结构标签
    EXTRACTION_NAME_FOLDER: str = "解压至压缩文件名目录"  # 对应 "n"
    EXTRACTION_AUTO: str = "智能解压至目标目录"  # 对应 "a"

    LBL_OVERWRITE: str = "冲突处理:"  # 覆盖策略标签
    OVERWRITE_RENAME: str = "智能重命名"  # 对应 "r"
    OVERWRITE_OVERWRITE: str = "覆盖同名文件"  # 对应 "o"
    OVERWRITE_SKIP: str = "跳过同名文件"  # 对应 "s"

    # 检索引擎与策略
    LBL_ENGINE: str = "检索引擎:"  # 引擎选择标签
    ENGINE_COLLECT_ARCHIVES: str = "标准归档扫描器"  # 对应 "collect_archives"
    CB_DEEP: str = "深度遍历子目录"  # 深度递归开关
    CB_FORCE: str = "强制尝试解压"  # 暴力尝试开关

    # 压缩模式专属选项
    LBL_ARCHIVE_FMT: str = "压缩格式:"  # 格式选择标签
    LBL_LEVEL: str = "压缩等级:"  # 压缩等级微调标签
    CB_ROOT: str = "包含根目录"  # 保留根路径开关
    CB_TAG_MEDIA: str = "媒体量统计"  # 统计图片/视频数量体积并加标签
    TIP_TAG_MEDIA: str = "统计目录内媒体数量和大小，追加标记"
    CB_CLEAN_NONMEDIA: str = "清理非媒体"  # 剔除非媒体垃圾文件
    TIP_CLEAN_NONMEDIA: str = "压缩前将目录内非图片和视频的冗余文件安全移至回收站 (遇归档文件自动熔断)"

    CB_TEST: str = "压缩后测试"  # 压缩后测试勾选框
    TIP_TEST: str = "压缩完成后自动校验生成的归档文件完整性"  # 压缩后测试提示说明
    VOLUME_PLACEHOLDER: str = "分卷大小 (例: 100M, 1G，留空不分卷)"  # 分卷占位符
    EXCLUDE_PLACEHOLDER: str = "排除扩展名 (半角逗号分隔，例: txt, bak, log)"  # 排除项占位符

    # 压缩检索引擎与策略
    ENGINE_COMPRESS_CHILDREN: str = "按子项分别压缩"  # 对应 "children"
    ENGINE_COMPRESS_DIRECT: str = "将输入整体打包"  # 对应 "direct"
    ENGINE_COMPRESS_LEAF: str = "递归叶子目录"  # 对应 "leaf"

    # 按子项压缩专属形参文案
    CB_SKIP_FILES: str = "跳过文件"
    TIP_SKIP_FILES: str = "勾选后，在按子项分别压缩时将仅压缩子目录，忽略直接位于根目录下的文件"

    # 递归叶子目录压缩专属形参文案
    LBL_LEAF_ALLOW: str = "目标过滤:"  # 叶子过滤类型标签
    LEAF_ALLOW_MEDIA: str = "纯媒体目录"  # 对应 "media"
    LEAF_ALLOW_IMAGE: str = "纯图片目录"  # 对应 "image"
    LEAF_ALLOW_VIDEO: str = "纯视频目录"  # 对应 "video"
    LEAF_ALLOW_NONE: str = "不限格式"  # 对应 "none"
    CB_FAST: str = "快速判定"  # 快速嗅探开关


class ExtractOptionsCardText:
    """解压配置面板专属文案常量"""

    TITLE_SECTION_GENERAL: str = "通用选项"  # 参数分组标题：常规
    TITLE_SECTION_ENGINE: str = "检索引擎与策略"  # 参数分组标题：引擎

    # 解压模式专属选项
    CB_AUTO_PWD: str = "自动匹配密码本"  # 密码本自动回填开关
    LBL_EXTRACTION: str = "解压模式:"  # 解压目录结构标签
    EXTRACTION_NAME_FOLDER: str = "解压至压缩文件名目录"  # 对应 "n"
    EXTRACTION_AUTO: str = "智能解压至目标目录"  # 对应 "a"

    LBL_OVERWRITE: str = "冲突处理:"  # 覆盖策略标签
    OVERWRITE_RENAME: str = "智能重命名"  # 对应 "r"
    OVERWRITE_OVERWRITE: str = "覆盖同名文件"  # 对应 "o"
    OVERWRITE_SKIP: str = "跳过同名文件"  # 对应 "s"

    # 检索引擎与策略
    LBL_ENGINE: str = "检索引擎:"  # 引擎选择标签
    ENGINE_COLLECT_ARCHIVES: str = "标准归档扫描器"  # 对应 "collect_archives"
    CB_DEEP: str = "深度遍历子目录"  # 深度递归开关
    CB_FORCE: str = "强制尝试解压"  # 暴力尝试开关


class ArchiveViewText:
    """归档工作台主视图文案常量"""

    # 页面标题与模式切换
    PAGE_TITLE: str = "归档处理"  # 工作台主标题
    TAB_EXTRACT: str = "解压归档"  # 顶部解压分段标签
    TAB_COMPRESS: str = "压缩归档"  # 顶部压缩分段标签

    # 执行状态与任务控制
    STATUS_BUSY_EXTRACT: str = "解压中..."  # 解压运行中状态文本
    STATUS_BUSY_COMPRESS: str = "压缩中..."  # 压缩运行中状态文本
    QUEUE_TITLE_FORMAT: str = "任务队列 (执行中 {running} 项，等待 {queued} 项)"  # 当前任务与等待任务数量
    QUEUE_STATUS_RUNNING: str = "正在执行"  # 队列中当前运行任务的状态
    QUEUE_STATUS_CANCELING: str = "正在停止当前归档操作"  # 显示子进程终止过程
    QUEUE_STATUS_QUEUED: str = "等待中"  # 尚未开始的任务状态
    QUEUE_BUTTON_CANCEL: str = "取消"  # 当前运行任务取消按钮
    QUEUE_BUTTON_CANCELING: str = "取消中"  # 取消请求已提交后的按钮状态
    QUEUE_BUTTON_REMOVE: str = "移除"  # 等待任务移除按钮
    STATUS_TASK_CANCELED: str = "任务已取消"  # 任务取消完成提示
    STATUS_EXTRACT_ALL_FINISHED: str = "全部归档解压与收尾整理已完成"  # 解压全流程完成提示
    STATUS_COMPRESS_ALL_FINISHED: str = "全部归档压缩与收尾整理已完成"  # 压缩全流程完成提示

    # 任务摘要与标题拼接
    TASK_ACTION_EXTRACT: str = "解压"  # 任务标题动作前缀：解压
    TASK_ACTION_COMPRESS: str = "压缩"  # 任务标题动作前缀：压缩
    TASK_ITEMS_MORE_FORMAT: str = " 等 {count} 项"  # 超过两条源路径时的数量后缀
    TASK_TITLE_FORMAT: str = "{action} · {summary}"  # 队列条目主标题模板

    # 告警与校验提示
    WARN_TASK_RUNNING: str = "当前已有归档任务正在执行中，请等待完成"  # 任务并发拦截警告
    WARN_NO_SOURCES: str = "未选择任何待处理的源目标！"  # 未录入源路径警告

    # 执行结果通知 - 解压 (InfoBar)
    NOTIFY_EXTRACT_SUCCESS_TITLE: str = "解压完成"  # 解压全部成功弹窗标题
    NOTIFY_EXTRACT_SUCCESS_CONTENT: str = "全部 {count} 项源目标已成功解压！"  # 解压全部成功弹窗正文
    NOTIFY_EXTRACT_FAIL_TITLE: str = "解压完成 (存在失败)"  # 解压存在失败弹窗标题
    NOTIFY_EXTRACT_FAIL_CONTENT: str = "成功: {success} 项，失败: {fail} 项，详情请查看执行日志"  # 解压存在失败弹窗正文

    # 执行结果通知 - 压缩 (InfoBar)
    NOTIFY_COMPRESS_SUCCESS_TITLE: str = "压缩完成"  # 压缩全部成功弹窗标题
    NOTIFY_COMPRESS_SUCCESS_CONTENT: str = "全部 {count} 项源目标已成功生成归档！"  # 压缩全部成功弹窗正文
    NOTIFY_COMPRESS_FAIL_TITLE: str = "压缩完成 (存在失败)"  # 压缩存在失败弹窗标题
    NOTIFY_COMPRESS_FAIL_CONTENT: str = "成功: {success} 项，失败: {fail} 项，详情请查看执行日志"  # 压缩存在失败弹窗正文

    # 日志反馈文本
    LOG_SOURCES_DROPPED: str = "已选取源目标，共 {count} 项"  # 拖拽放入路径日志
    LOG_COMPRESS_SUBMITTED: str = "提交压缩任务，源目标共 {count} 项"  # 压缩任务提交日志
    LOG_TASK_REMOVED: str = "已从队列移除任务：{title}"  # 从等待队列移除任务日志

    # 日志控制台按钮的动态悬浮提示
    TIP_SHOW_LOG_WINDOW: str = "弹出执行日志控制台"  # 当前关闭时悬停提示
    TIP_HIDE_LOG_WINDOW: str = "收起执行日志控制台"  # 当前开启时悬停提示


class PathListCardText:
    """动态源路径列表组件文案常量"""

    # 输入提示与按钮动作
    SRC_PLACEHOLDER: str = "选择或拖拽源目标到此处..."  # 路径输入框占位符
    BTN_BROWSE: str = "浏览"  # 拆分主按钮文本

    # 浮动提示文案
    TIP_BROWSE_MAIN: str = "选择文件 (支持多选)"  # 拆分主按钮 ToolTip
    TIP_BROWSE_DROP: str = "更多选项：选择目录"  # 拆分下拉箭头 ToolTip
    TIP_ADD_ROW: str = "添加新行"  # 新增行操作 ToolTip
    TIP_REMOVE_ROW: str = "移除此行"  # 移除行操作 ToolTip

    # 下拉菜单操作
    MENU_CHOOSE_FOLDER: str = "选择目录"  # 菜单目录导入项文案

    # 本地对话框配置
    DIALOG_CHOOSE_FILES_TITLE: str = "选择文件 (支持多选)"  # 多选文件弹窗标题
    DIALOG_CHOOSE_FILES_FILTER: str = "Archive Files (*.zip *.rar *.7z *.tar *.gz *.bz2);;All Files (*.*)"  # 归档后缀过滤器
    DIALOG_CHOOSE_FOLDER_TITLE: str = "选择目录"  # 目录选择弹窗标题
