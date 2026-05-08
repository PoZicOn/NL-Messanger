import os
import sys
import subprocess

def install_requirements():
    """Установка необходимых пакетов"""
    print("Установка зависимостей...")
    
    requirements = [
        "flet>=0.21.0",
        "pyinstaller"
    ]
    
    for package in requirements:
        subprocess.run([sys.executable, "-m", "pip", "install", package])
    
    print("Зависимости установлены!")

def build_exe():
    """Сборка приложения в exe файл"""
    print("\nНачинаем сборку приложения...")
    print("=" * 50)
    
    # Параметры сборки
    build_args = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",           # Один exe файл
        "--windowed",          # Без консоли
        "--name", "Messenger Pro",
        "--add-data", f"models.py{os.pathsep}.",
        "--add-data", f"components.py{os.pathsep}.",
        "--add-data", f"settings_view.py{os.pathsep}.",
        "--add-data", f"chat_settings_view.py{os.pathsep}.",
        "--add-data", f"auth_view.py{os.pathsep}.",
        "--add-data", f"network.py{os.pathsep}.",
        "run_windows.py"
    ]
    
    # Добавляем иконку если есть
    if os.path.exists("messenger.ico"):
        build_args.insert(-1, "--icon")
        build_args.insert(-1, "messenger.ico")
    
    # Запуск сборки
    result = subprocess.run(build_args)
    
    if result.returncode == 0:
        print("=" * 50)
        print("Сборка успешно завершена!")
        print(f"EXE файл: dist{os.sep}Messenger Pro.exe")
    else:
        print("Ошибка при сборке!")
        return False
    
    return True

if __name__ == "__main__":
    install_requirements()
    build_exe()