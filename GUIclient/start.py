"""
Запуск Messenger Pro
"""
import sys
import os

def main():
    """Запуск приложения"""
    from main import main as app_main
    import flet as ft
    
    print("Запуск Messenger Pro...")
    print("=" * 30)
    
    ft.app(
        target=app_main,
        view=ft.FLET_APP,
        assets_dir="assets"
    )

if __name__ == "__main__":
    main()