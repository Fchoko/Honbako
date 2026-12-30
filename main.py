import sys

sys.dont_write_bytecode = True  # 不生成 __pycache__ 文件

# cdfuc_root = os.environ.get("HONBAKO_CDFUC_DIR", "").strip()  # 按显式配置接入独立维护的 cdfuc
# if cdfuc_root:
#     sys.path.insert(0, str(Path(cdfuc_root).expanduser().resolve()))

from PySide6.QtWidgets import QApplication
from qfluentwidgets.common.config import qconfig

qconfig.save = lambda: None  # 拦截 QFluentWidgets 的自带自动保存，防止与自定义 config 冲突

from app.main_window import MainWindow

if __name__ == "__main__":
    app = QApplication(sys.argv)  # 实例化 QApplication 应用程序对象
    window = MainWindow()  # 实例化并展示主窗口
    window.show()
    sys.exit(app.exec())  # 进入 Qt 应用程序主事件循环
