class PasswordDialogText:
    """密码录入与编辑弹窗文案常量"""

    # 弹窗标题
    TITLE_ADD: str = "添加密码条目"  # 新增模式弹窗标题
    TITLE_EDIT: str = "编辑密码条目"  # 编辑模式弹窗标题

    # 顶部模式切换
    TAB_SINGLE: str = "单条录入"  # 单条分页切换按钮文案
    TAB_BATCH: str = "批量导入"  # 批量分页切换按钮文案

    # 单条录入分页
    INPUT_PWD_PLACEHOLDER: str = "请输入密码内容 (必填)..."  # 单条密码输入占位
    TOOLTIP_TOGGLE_PWD: str = "切换明密文回显"  # 密码明密文眼睛按钮提示
    FREQ_HEADER_TITLE: str = "常用标签 (点击追加):"  # 常用标签组标题
    FREQ_TOOLTIP_COUNT: str = "当前已被 {count} 个密码引用"  # 常用标签频次提示
    LABEL_CREATED_AT: str = "添加时间"  # 密码记录首次创建时间
    LABEL_LAST_USED_AT: str = "最近使用"  # 密码最近一次命中时间

    # 批量导入分页
    BATCH_TEXT_PLACEHOLDER: str = "每行一条密码，支持批量粘贴录入..."  # 批量多行文本框提示
    BATCH_TAG_HINT: str = "统一归类标签 (为当前批次的所有密码统一附带):"  # 批量标签说明

    # 校验与错误提示
    ERR_EMPTY_PWD_TITLE: str = "请输入密码"  # 密码为空警告标题
    ERR_EMPTY_PWD_CONTENT: str = "单条录入模式下，密码内容不能为空"  # 单条密码为空警告正文
    ERR_EMPTY_BATCH_CONTENT: str = "批量导入模式下，至少需要输入一行非空密码"  # 批量密码为空警告正文

    # 底部操作栏
    BTN_CANCEL: str = "取消"  # 取消按钮文案
    BTN_CONFIRM: str = "确定"  # 确定按钮文案


class PasswordViewText:
    """密码本主视图文案常量"""

    # 页面标题与统计
    PAGE_TITLE: str = "密码本管理"  # 页面大标题
    TOTAL_COUNT: str = "总收录: {count} 个条目"  # 条目总数统计
    MATCHED_COUNT: str = "匹配到: {count} / {total} 个条目"  # 过滤检索命中统计

    # 工具栏
    SEARCH_PLACEHOLDER: str = "搜索密码或标签..."  # 检索框占位提示
    BTN_ADD: str = "新增密码"  # 新增主按钮文案
    BTN_TAG_MANAGE: str = "标签管理"  # 标签管理入口按钮文案
    TOOLTIP_REFRESH: str = "刷新列表"  # 刷新按钮工具提示
    TOOLTIP_EXPORT: str = "导出密码本"  # 导出按钮工具提示
    TOOLTIP_TOGGLE_MASK: str = "切换明文/密文显示"  # 脱敏切换工具提示

    # 表格表头
    COL_INDEX: str = "#"  # 序号列
    COL_PASSWORD: str = "密码内容"  # 密码列
    COL_TAGS: str = "标签"  # 标签列
    COL_COUNT: str = "命中次数"  # 统计列
    COL_ACTIONS: str = "操作"  # 操作列

    # 条目操作与反馈
    LABEL_EMPTY_PWD: str = "<空密码>"  # 空密码占位文本
    LABEL_EMPTY_TAGS: str = "无"  # 无标签时的回显文本
    TOOLTIP_COPY: str = "复制密码到剪贴板"  # 复制操作提示
    TOOLTIP_EDIT: str = "编辑此条目"  # 编辑操作提示
    TOOLTIP_DELETE: str = "删除此密码记录"  # 删除操作提示
    MSG_COPIED: str = "密码已成功复制到剪贴板"  # 复制成功通知
    CONFIRM_DEL_TITLE: str = "确认删除"  # 删除确认弹窗标题
    CONFIRM_DEL_CONTENT: str = "确定要删除该密码记录吗?"  # 删除确认弹窗正文

    # 重复密码合并确认对话框
    MERGE_CONFIRM_TITLE: str = "检测到重复密码"  # 重复弹窗标题
    MERGE_CONFIRM_CONTENT: str = (
        "密码 '{pwd}' 在库中已存在\n\n"
        "现有标签: {old_tags}\n"
        "新增标签: {new_tags}\n\n"
        "是否将上述标签合并到现有条目中?"
    )  # 重复合并提示正文

    # 导出功能文案
    EXPORT_DIALOG_TITLE: str = "导出密码本至文件"  # 导出文件对话框标题
    EXPORT_DEFAULT_FILENAME: str = "passwords_export.txt"  # 导出默认文件名
    EXPORT_FILE_FILTER: str = "文本文档 (*.txt);;所有文件 (*.*)"  # 导出文件过滤器
    EXPORT_EMPTY_WARNING: str = "当前密码本为空，无需导出"  # 空密码本导出警告
    EXPORT_SUCCESS_TITLE: str = "导出成功"  # 导出成功提示标题
    EXPORT_SUCCESS_CONTENT: str = "已成功导出 {count} 个条目至目标文件"  # 导出成功正文
    EXPORT_FAIL_TITLE: str = "导出失败"  # 导出异常提示标题


class TagBadgeText:
    """标签微徽章文案常量"""

    TOOLTIP_REMOVE: str = "移除标签 '{tag}'"  # 移除按钮工具提示
    EXPAND_HINT: str = "点击查看完整隐藏标签"  # 溢出胶囊工具提示
    FLYOUT_TITLE: str = "完整分类标签"  # 气泡弹窗标题


class TagInputBoxText:
    """流式标签输入框文案常量"""

    PLACEHOLDER_NORMAL: str = "输入标签并回车..."  # 空容器状态下的占位文案（杜绝截断）
    PLACEHOLDER_COMPACT: str = "添加标签..."  # 已有胶囊时的紧凑占位文案


class TagsDialogText:
    """全局标签管理弹窗文案常量"""

    TITLE: str = "标签管理"  # 窗口标题
    SUBTITLE: str = "密码库标签管理"  # 副标题
    CONTENT: str = "查看各标签的关联引用数量，支持批量重命名与解绑移除"  # 功能描述
    SEARCH_PLACEHOLDER: str = "搜索标签名称..."  # 搜索框占位提示

    HEADER_TAG: str = "标签"  # 表头：标签名
    HEADER_COUNT: str = "关联条目"  # 表头：数量
    HEADER_ACTIONS: str = "操作"  # 表头：操作列

    COUNT_SUFFIX: str = "{count} 条记录"  # 计数胶囊显示文本
    COUNT_BADGE_TOOLTIP: str = "点击查看关联密码明细"  # 计数胶囊悬浮提示
    FLYOUT_TITLE: str = "关联密码明细"  # 气泡浮窗标题
    MORE_ITEMS_HINT: str = "... 等共多出 {count} 条记录"  # 浮窗溢出提示
    EMPTY_PWD_PLACEHOLDER: str = "<空密码>"  # 浮窗中空密码占位
    COPY_TOOLTIP: str = "复制此密码"  # 复制明文按钮提示
    COPY_SUCCESS: str = "密码已成功复制"  # 复制完成提示

    TOOLTIP_EDIT: str = "重命名此标签"  # 编辑重命名按钮提示
    TOOLTIP_DELETE: str = "从所有记录中移除此标签"  # 解绑删除按钮提示

    # 重命名弹窗
    RENAME_TITLE: str = "重命名标签"  # 重命名弹窗标题
    RENAME_CONTENT: str = "将影响当前已绑定此标签的 {count} 条密码记录："  # 重命名受影响提示
    BTN_CONFIRM: str = "确定"  # 确定按钮
    BTN_CANCEL: str = "取消"  # 取消按钮

    # 删除确认弹窗
    CONFIRM_DELETE_TITLE: str = "解绑标签确认"  # 解绑确认标题
    CONFIRM_DELETE_CONTENT: str = "确定要从关联的 {count} 条记录中解除并移除标签 '{tag}' 吗？"  # 解绑确认正文

    BTN_CLOSE: str = "关闭"  # 底部关闭按钮文案
