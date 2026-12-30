from PySide6.QtWidgets import QWidget
from qfluentwidgets import isDarkTheme

from common import config


# ============================== 半透明卡片主题样式 ==============================

def _apply_surface_style(
        container: QWidget,
        *,
        object_name: str,
        radius: int,
        image_opacity: str,
        normal_opacity: str,
        light_rgb: tuple[int, int, int],
        dark_rgb: tuple[int, int, int],
        light_border: str,
        dark_border: str = "rgba(255, 255, 255, 0.08)",
) -> None:
    """
    统一计算并应用半透明卡片表面样式（深浅色与图片主题自适应）。

    :param container: 目标容器控件
    :param object_name: QSS 匹配的 QWidget 对象名
    :param radius: 圆角半径（px）
    :param image_opacity: 图片主题下的不透明度
    :param normal_opacity: 常规主题下的不透明度
    :param light_rgb: 浅色模式背景 RGB
    :param dark_rgb: 深色模式背景 RGB
    :param light_border: 浅色模式边框色
    :param dark_border: 深色模式边框色
    """
    dark = isDarkTheme()
    image_theme = config.settings.general_theme == "Image"
    opacity = image_opacity if image_theme else normal_opacity

    r, g, b = dark_rgb if dark else light_rgb
    bg_color = f"rgba({r}, {g}, {b}, {opacity})"
    border_color = dark_border if dark else light_border
    text_color = "#FFFFFF" if dark else "#000000"  # 根据深浅主题自适应文字颜色

    container.setStyleSheet(f"""
        QWidget#{object_name} {{
            background-color: {bg_color};
            border: 1px solid {border_color};
            border-radius: {radius}px;
            color: {text_color};
        }}
    """)


def apply_drawer_style(drawer: QWidget) -> None:
    """
    根据当前深浅色模式动态计算并渲染更多选项容器的背景色、边框样式以及文字颜色。

    :param drawer: 更多选项抽屉容器控件
    """
    _apply_surface_style(
        drawer,
        object_name="MoreOptionsDrawer",
        radius=10,
        image_opacity="0.40",
        normal_opacity="0.85",
        light_rgb=(242, 243, 245),
        dark_rgb=(40, 40, 40),
        light_border="rgba(0, 0, 0, 0.06)",
    )


def apply_section_style(container: QWidget) -> None:
    """
    根据当前深浅主题动态渲染区块容器的背景色、边框及全局文字颜色。

    :param container: 目标区块容器控件
    """
    _apply_surface_style(
        container,
        object_name="SectionContainer",
        radius=8,
        image_opacity="0.30",
        normal_opacity="0.65",
        light_rgb=(255, 255, 255),
        dark_rgb=(32, 32, 32),
        light_border="rgba(0, 0, 0, 0.08)",
    )
