import flet as ft
from models import Message


class ChatMessage(ft.Column):
    def __init__(self, message: Message):
        super().__init__()
        self.tight = True

        # Основной контейнер для текста сообщения
        message_content = ft.Column([
            ft.Text(message.user_name, weight=ft.FontWeight.BOLD, size=12),
            ft.Container(
                content=ft.Text(message.text, selectable=True),
                bgcolor="surfacevariant",
                padding=10,
                border_radius=10,
            ),
        ], spacing=2, tight=True)

        # Вставка файла
        if hasattr(message, "file_path") and message.file_path:
            message_content.controls.append(
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.INSERT_DRIVE_FILE_OUTLINED, size=16),
                        ft.Text(message.file_path, size=12, italic=True)
                    ], spacing=5),
                    bgcolor="white10",
                    padding=8,
                    border_radius=5,
                    margin=ft.margin.only(top=5)
                )
            )

        self.controls = [
            ft.Row([
                ft.CircleAvatar(
                    content=ft.Text(message.user_name[:1].capitalize()),
                    bgcolor="amber",
                ),
                message_content
            ], alignment=ft.MainAxisAlignment.START)
        ]


class FriendItem(ft.Container):
    def __init__(self, user_name: str, on_select):
        super().__init__()
        self.user_name = user_name
        self.data = user_name
        self.on_select = on_select
        self.padding = 10
        self.border_radius = 10
        # Обработчик клика
        self.on_click = lambda _: self.on_select(self.user_name)

        self.content = ft.Row([
            ft.CircleAvatar(
                content=ft.Text(self.user_name[:1].capitalize()),
                foreground_image_src=f"https://picsum.photos/seed/{self.user_name}/200",
            ),
            ft.Text(self.user_name, weight=ft.FontWeight.W_100),
        ], spacing=10)