import flet as ft

def get_chat_settings_dialog(page: ft.Page, chat_name: str, on_leave):
    """Диалог настроек чата с поддержкой серверных операций"""
    
    session_key = f"members_{chat_name}"
    is_group = page.session.store.get(session_key) is not None
    current_members = page.session.store.get(session_key) or []

    def handle_confirm_action(e):
        confirm_dialog.open = False
        settings_dialog.open = False
        if on_leave:
            on_leave(chat_name)
        page.update()

    # Элементы диалога подтверждения
    action_title = "Покинуть группу" if is_group else "Удалить чат"
    action_icon = ft.Icons.EXIT_TO_APP if is_group else ft.Icons.DELETE_FOREVER
    confirm_text = f"Вы уверены, что хотите {action_title.lower()} '{chat_name}'?"

    confirm_dialog = ft.AlertDialog(
        title=ft.Text("Подтверждение"),
        content=ft.Text(confirm_text),
        actions=[
            ft.TextButton("Отмена", on_click=lambda _: (
                setattr(confirm_dialog, "open", False),
                page.update()
            )),
            ft.ElevatedButton(
                "Да, подтверждаю", 
                bgcolor=ft.Colors.RED, 
                color=ft.Colors.WHITE, 
                on_click=handle_confirm_action
            ),
        ],
    )

    content_controls = []

    # Секция для групп
    if is_group:
        new_member_input = ft.TextField(
            label="Имя нового участника",
            text_size=14,
            height=40,
            expand=True
        )

        def add_member(e):
            if new_member_input.value:
                name = new_member_input.value
                if name not in current_members:
                    current_members.append(name)
                    page.session.store.set(session_key, current_members)
                    
                    # Отправка на сервер при необходимости
                    if page.session.store.get("use_server") and hasattr(page, 'network_client'):
                        page.network_client.send({
                            "type": "add_member",
                            "token": page.network_client.token,
                            "room_name": chat_name,
                            "username": name
                        })
                    
                    new_member_input.value = ""
                    render_members()
                    page.update()

        def delete_member(m_name):
            if m_name in current_members:
                current_members.remove(m_name)
                page.session.store.set(session_key, current_members)
                
                # Отправка на сервер при необходимости
                if page.session.store.get("use_server") and hasattr(page, 'network_client'):
                    page.network_client.send({
                        "type": "remove_member",
                        "token": page.network_client.token,
                        "room_name": chat_name,
                        "username": m_name
                    })
                
                render_members()
                page.update()

        def render_members():
            members_list.controls.clear()
            for m in current_members:
                is_me = m == "Вы"
                members_list.controls.append(
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.PERSON),
                        title=ft.Text(m),
                        trailing=ft.IconButton(
                            ft.Icons.DELETE_OUTLINE,
                            visible=not is_me,
                            on_click=lambda e, name=m: delete_member(name)
                        ) if not is_me else None
                    )
                )

        members_list = ft.Column(scroll=ft.ScrollMode.AUTO, height=150)
        render_members()

        content_controls.extend([
            ft.Text("Участники", weight="bold"),
            ft.Row([
                new_member_input,
                ft.IconButton(ft.Icons.ADD_BOX_OUTLINED, on_click=add_member, tooltip="Добавить")
            ]),
            members_list,
            ft.Divider()
        ])

    # Кнопка удаления/выхода
    content_controls.append(
        ft.ElevatedButton(
            action_title,
            icon=action_icon,
            color=ft.Colors.RED,
            width=400,
            on_click=lambda e: (
                page.overlay.append(confirm_dialog), 
                setattr(confirm_dialog, "open", True), 
                page.update()
            )
        )
    )

    settings_dialog = ft.AlertDialog(
        title=ft.Text(f"Настройки: {chat_name}"),
        content=ft.Column(content_controls, tight=True, width=350),
        actions=[
            ft.TextButton("Закрыть", on_click=lambda _: (
                setattr(settings_dialog, "open", False),
                page.update()
            ))
        ]
    )
    return settings_dialog