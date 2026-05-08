import sys
import os

# Скрываем консоль Windows при запуске
if sys.platform == "win32":
    import ctypes
    try:
        ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)
    except:
        pass

# Запуск приложения
if __name__ == "__main__":
    from main import main
    import flet as ft
    
    # Для новых версий Flet (0.21+)
    ft.app(
        target=main
    )