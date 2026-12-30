"""构建 Honbako，并迁移当前图片主题所需的壁纸和设置。"""

from pathlib import Path
import shutil
import subprocess
import sys

import yaml


def _copy_image_theme(project_dir: Path, output_dir: Path) -> bool:
    """复制当前图片主题及必要设置；图片主题无法携带时返回 False。"""
    source_settings = project_dir / "data" / "setting.yaml"
    if not source_settings.is_file():
        return True

    try:
        settings = yaml.safe_load(source_settings.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        print(f"无法读取图片主题设置，已停止构建：{error}")
        return False

    if not isinstance(settings, dict) or settings.get("general_theme") != "Image":
        return True

    image_value = settings.get("general_theme_image")
    if not image_value:
        print("图片主题没有壁纸路径，已停止构建。")
        return False

    source_image = Path(str(image_value)).expanduser()
    if not source_image.is_absolute():
        source_image = project_dir / source_image
    try:
        source_image = source_image.resolve(strict=True)
    except OSError as error:
        print(f"无法读取当前图片主题壁纸，已停止构建：{error}")
        return False

    if not source_image.is_file():
        print(f"图片主题路径不是文件，已停止构建：{source_image}")
        return False

    data_dir = output_dir / "data"
    theme_dir = data_dir / "themes"
    theme_dir.mkdir(parents=True, exist_ok=True)
    target_image = theme_dir / f"wallpaper{source_image.suffix.lower()}"
    try:
        shutil.copy2(source_image, target_image)
    except OSError as error:
        print(f"无法复制图片主题壁纸，已停止构建：{error}")
        return False

    theme_settings = {
        "general_theme": "Image",
        "general_theme_image": str(target_image.resolve()),
        "general_theme_image_overlay": settings.get("general_theme_image_overlay", 30),
    }
    target_settings = data_dir / "setting.yaml"
    if target_settings.is_file():
        try:
            packaged_settings = yaml.safe_load(target_settings.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as error:
            print(f"无法更新输出目录中的主题设置，已停止构建：{error}")
            return False
        if not isinstance(packaged_settings, dict):
            print("输出目录中的设置文件格式无效，已停止构建。")
            return False
        packaged_settings.update(theme_settings)
    else:
        packaged_settings = theme_settings

    try:
        target_settings.write_text(
            yaml.safe_dump(packaged_settings, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
    except OSError as error:
        print(f"无法保存输出目录中的主题设置，已停止构建：{error}")
        return False

    print(f"已将图片主题复制到：{target_image}")
    return True


def main() -> int:
    """从项目根目录执行 PyInstaller spec 构建。"""
    project_dir = Path(__file__).resolve().parent
    spec_file = project_dir / "main.spec"
    output_dir = project_dir / "dist" / "Honbako"

    if not spec_file.is_file():
        print(f"找不到打包配置文件：{spec_file}")
        return 1

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        str(spec_file),
    ]
    result = subprocess.run(command, cwd=project_dir, check=False)
    if result.returncode != 0:
        return result.returncode

    if not _copy_image_theme(project_dir, output_dir):
        return 1

    print(f"构建完成：{output_dir / 'Honbako.exe'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
