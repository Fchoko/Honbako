# Honbako

个人维护的 Windows 桌面归档与密码管理工具，提供压缩、解压、密码记录和应用设置功能。

## 环境要求

- Windows 10 或更新版本
- Python 3.10 或更新版本
- Git

## 安装依赖

在项目根目录打开 PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 运行

```powershell
python main.py
```

## 打包

在启用依赖的虚拟环境中，从项目根目录运行：

```powershell
python build.py
```

构建产物位于 `dist\Honbako`，分发时复制整个目录。构建配置会收集 Qt 图片插件、`cdfuc` 的便携归档引擎和 `filetype`。

若当前设置启用了图片主题，构建脚本会复制当前壁纸并写入对应的打包路径；无法读取或复制壁纸时会停止构建。

## 运行数据

程序将配置、密码数据库、主题图片和日志保存在 exe 所在目录旁的 `data` 与 `logs` 中。公开仓库不要提交个人数据库、配置、主题图片、日志、`.idea/` 或构建产物。
