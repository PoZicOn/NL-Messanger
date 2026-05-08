import flet as ft

def get_settings_dialog(page: ft.Page, on_bio_change=None):
    # Функция смены темы
    def toggle_theme(e):
        page.theme_mode = ft.ThemeMode.LIGHT if e.control.value == False else ft.ThemeMode.DARK
        page.update()

    # Поле описания профиля
    bio_input = ft.TextField(
        label="Описание профиля",
        hint_text="Расскажите о себе...",
        value="",
        multiline=True,
        min_lines=2,
        max_lines=3,
    )

    # Основной контент окна
    content = ft.Column([
        ft.Row([
            ft.CircleAvatar(
                radius=35,
                content=ft.Icon(ft.Icons.PERSON, size=40),
                bgcolor=ft.Colors.BLUE_GREY_800
            ),
        ], alignment=ft.MainAxisAlignment.CENTER),
        ft.Divider(),
        bio_input,
        ft.Divider(),
        ft.Text("Интерфейс", weight=ft.FontWeight.BOLD),
        ft.Switch(
            label="Темная тема",
            value=page.theme_mode == ft.ThemeMode.DARK,
            on_change=toggle_theme
        ),
    ], tight=True, spacing=15)

    def handle_ok(e):
        if on_bio_change:
            on_bio_change(bio_input.value)
        settings_dialog.open = False
        page.update()

    settings_dialog = ft.AlertDialog(
        title=ft.Text("Настройки аккаунта"),
        content=content,
        actions=[
            ft.ElevatedButton("ОК", on_click=handle_ok, bgcolor="blue", color="white"),
        ],
    )

    return settings_dialog