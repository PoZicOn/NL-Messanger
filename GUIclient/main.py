import flet as ft
import json
import os
from models import Message
from components import ChatMessage, FriendItem
from settings_view import get_settings_dialog
from chat_settings_view import get_chat_settings_dialog
from auth_view import get_auth_view
from network import ChatClient


def main(page: ft.Page):
    # --- ИНИЦИАЛИЗАЦИЯ СЕТЕВОГО КЛИЕНТА ---
    client = ChatClient()
    page.network_client = client
    
    # --- НАСТРОЙКИ СТРАНИЦЫ ---
    page.title = "Messenger Pro"
    page.padding = 0
    page.spacing = 0
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 1200
    page.window.height = 700
    page.window.min_width = 800
    page.window.min_height = 600
    
    CHATS_FILE = "chats_data.json"
    
    # --- ДАННЫЕ И СОСТОЯНИЕ ---
    user_state = {"name": "", "bio": "", "use_server": True, "is_logged_in": False}
    
    chats_history = {}
    room_ids = {}
    active_chat = [None]
    pending_invitations = []
    incoming_requests = []

    def load_chats():
        """Загрузка сохраненных чатов из файла"""
        nonlocal chats_history, room_ids
        username = user_state["name"]
        if not username:
            print("[MAIN] Нет имени пользователя для загрузки чатов")
            return False
            
        if os.path.exists(CHATS_FILE):
            try:
                with open(CHATS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if username in data:
                        user_data = data[username]
                        chats_history = user_data.get("chats", {})
                        room_ids = user_data.get("room_ids", {})
                        print(f"[MAIN] ЗАГРУЖЕНЫ ЧАТЫ для {username}: {list(chats_history.keys())}")
                        print(f"[MAIN] ЗАГРУЖЕНЫ room_ids: {room_ids}")
                        print(f"[MAIN] Сообщения: { {k: len(v) for k, v in chats_history.items()} }")
                        return True
                    else:
                        print(f"[MAIN] Нет сохраненных чатов для {username}")
                        chats_history = {}
                        room_ids = {}
            except Exception as e:
                print(f"[MAIN] Ошибка загрузки чатов: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"[MAIN] Файл {CHATS_FILE} не существует, создаем новый")
        
        return False

    def save_chats():
        """Сохранение чатов в файл"""
        username = user_state["name"]
        if not username:
            print("[MAIN] Нет имени пользователя для сохранения")
            return
        
        if not chats_history:
            print("[MAIN] Нет чатов для сохранения")
            return
        
        try:
            # Загружаем все данные из файла
            all_data = {}
            if os.path.exists(CHATS_FILE):
                try:
                    with open(CHATS_FILE, 'r', encoding='utf-8') as f:
                        all_data = json.load(f)
                except:
                    all_data = {}
            
            # Обновляем данные текущего пользователя
            all_data[username] = {
                "chats": chats_history.copy(),
                "room_ids": room_ids.copy()
            }
            
            # Сохраняем в файл
            with open(CHATS_FILE, 'w', encoding='utf-8') as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)
            print(f"[MAIN] СОХРАНЕНЫ чаты для {username}: {list(chats_history.keys())}")
            print(f"[MAIN] СОХРАНЕНЫ сообщения: { {k: len(v) for k, v in chats_history.items()} }")
            print(f"[MAIN] Файл сохранен: {os.path.abspath(CHATS_FILE)}")
        except Exception as e:
            print(f"[MAIN] Ошибка сохранения чатов: {e}")
            import traceback
            traceback.print_exc()

    chat_view = ft.ListView(expand=True, spacing=10, auto_scroll=True, padding=20)
    chat_title = ft.Text("Выберите чат", size=16, weight=ft.FontWeight.BOLD)
    right_panel_name = ft.Text("", size=22, weight=ft.FontWeight.BOLD)
    main_avatar = ft.CircleAvatar(radius=50, content=ft.Text(""))
    center_panel = ft.Container(expand=3)
    friends_list = ft.ListView(expand=True)
    requests_list = ft.Column(spacing=0)

    new_message = ft.TextField(
        hint_text="Сообщение...",
        expand=True,
        border=ft.InputBorder.NONE,
        on_submit=lambda e: handle_send_click(e),
    )

    def refresh_chat_list():
        """Полностью обновляет список чатов в UI"""
        friends_list.controls.clear()
        for chat_name in chats_history.keys():
            item = FriendItem(chat_name, on_select=handle_chat_selection)
            item.data = chat_name
            friends_list.controls.append(item)
        print(f"[MAIN] UI список чатов обновлен: {list(chats_history.keys())}")

    # --- КОЛБЭКИ ДЛЯ СЕТЕВЫХ СОБЫТИЙ ---
    
    def on_server_message(data):
        """Обработка входящего сообщения"""
        room_id = data.get("room_id")
        sender_name = str(data.get("sender_name", data.get("user_id", "Unknown")))
        text = data.get("text", "")
        
        print(f"[MAIN] Получено сообщение: room={room_id}, from={sender_name}")
        
        # Ищем чат по room_id
        chat_name = None
        for name, rid in room_ids.items():
            if rid == room_id:
                chat_name = name
                break
        
        if not chat_name:
            chat_name = f"Room-{room_id}" if room_id else sender_name
        
        if chat_name not in room_ids and room_id:
            room_ids[chat_name] = room_id
        
        msg = Message(
            user_name=sender_name,
            text=text,
            message_type="chat_message"
        )
        
        if chat_name not in chats_history:
            chats_history[chat_name] = []
        chats_history[chat_name].append(msg)
        
        # Обновляем список чатов
        refresh_chat_list()
        
        # Обновляем UI если чат активен
        if active_chat[0] == chat_name:
            chat_view.controls.append(ChatMessage(msg))
        
        save_chats()
        page.update()

    def on_auth_success(data):
        """Вызывается при успешной авторизации"""
        print(f"[MAIN] Auth success: {data}")
        user_state["is_logged_in"] = True
        # Сначала загружаем чаты
        load_chats()
        # Потом показываем интерфейс
        show_messenger()

    def on_error(message):
        print(f"[MAIN] Error: {message}")
        page.snack_bar = ft.SnackBar(ft.Text(f"Ошибка: {message}"))
        page.snack_bar.open = True
        page.update()

    def on_friend_request(data):
        username = data.get("username")
        if username and username not in incoming_requests:
            incoming_requests.append(username)
            if hasattr(page, 'controls') and page.controls:
                render_requests()

    def on_friend_response(data):
        username = data.get("username")
        accepted = data.get("accept", False)
        if accepted and username:
            if username not in chats_history:
                chats_history[username] = []
                refresh_chat_list()
                save_chats()

    def on_room_created(data):
        room_name = data.get("room_name")
        room_id = data.get("room_id")
        if room_name and room_id:
            room_ids[room_name] = room_id
            client.join_room(room_id)
            
            if room_name not in chats_history:
                chats_history[room_name] = []
            refresh_chat_list()
            save_chats()
            handle_chat_selection(room_name)
            page.update()

    def on_disconnect():
        save_chats()

    # Регистрация колбэков
    client.callbacks["on_message"] = on_server_message
    client.callbacks["on_auth_success"] = on_auth_success
    client.callbacks["on_error"] = on_error
    client.callbacks["on_friend_request"] = on_friend_request
    client.callbacks["on_friend_response"] = on_friend_response
    client.callbacks["on_room_created"] = on_room_created
    client.callbacks["on_disconnect"] = on_disconnect

    # --- ЛОГИКА ИНТЕРФЕЙСА ---

    def get_chat_header():
        return ft.Container(
            content=ft.Row([
                chat_title,
                ft.IconButton(
                    icon=ft.Icons.MORE_VERT,
                    on_click=open_chat_settings
                )
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            padding=15,
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.WHITE10))
        )

    def render_requests():
        requests_list.controls.clear()
        if incoming_requests:
            requests_list.controls.append(
                ft.Container(
                    content=ft.Text("ЗАПРОСЫ В ДРУЗЬЯ", size=11, weight="bold", color="grey500"),
                    padding=ft.Padding.only(left=20, top=10, bottom=5)
                )
            )
            for name in incoming_requests:
                requests_list.controls.append(
                    ft.ListTile(
                        title=ft.Text(name, size=14),
                        trailing=ft.Row([
                            ft.IconButton(
                                icon=ft.Icons.CHECK_CIRCLE_OUTLINE,
                                icon_color="green",
                                tooltip="Принять",
                                on_click=lambda e, n=name: accept_request(n)
                            ),
                            ft.IconButton(
                                icon=ft.Icons.CLOSE_OUTLINED,
                                icon_color="red",
                                tooltip="Отклонить",
                                on_click=lambda e, n=name: reject_request(n)
                            ),
                        ], tight=True, spacing=0),
                        dense=True
                    )
                )
        page.update()

    def accept_request(name):
        if name in incoming_requests:
            incoming_requests.remove(name)
            if name not in chats_history:
                chats_history[name] = []
            refresh_chat_list()
            render_requests()
            client.respond_friend_request(name, accept=True)
            save_chats()
            handle_chat_selection(name)

    def reject_request(name):
        if name in incoming_requests:
            incoming_requests.remove(name)
            render_requests()
            client.respond_friend_request(name, accept=False)

    def handle_chat_selection(name: str):
        active_chat[0] = name
        chat_title.value = f"Чат: {name}"
        right_panel_name.value = name
        main_avatar.content = ft.Text(name[0].upper())
        center_panel.content.controls[0] = get_chat_header()

        chat_view.controls.clear()
        if name in chats_history and chats_history[name]:
            for msg in chats_history[name]:
                chat_view.controls.append(ChatMessage(msg))
            print(f"[MAIN] Показано {len(chats_history[name])} сообщений для чата {name}")
        else:
            chat_view.controls.append(
                ft.Text(f"Начало переписки с {name}", size=12, italic=True, color="grey500")
            )
        page.update()

    def handle_send_click(_):
        if new_message.value.strip() and active_chat[0]:
            chat_name = active_chat[0]
            msg = Message(
                user_name=user_state["name"] or "Я",
                text=new_message.value,
                message_type="chat_message"
            )
            
            if chat_name not in chats_history:
                chats_history[chat_name] = []
            chats_history[chat_name].append(msg)
            chat_view.controls.append(ChatMessage(msg))
            
            # Отправка на сервер
            if chat_name in room_ids:
                room_id = room_ids[chat_name]
                client.send_message(room_id, new_message.value)
                print(f"[MAIN] Отправлено в комнату {chat_name} (ID: {room_id}): {new_message.value}")
            
            new_message.value = ""
            save_chats()
            page.update()
            new_message.focus()

    def handle_abandon_chat(chat_name: str):
        if chat_name in chats_history:
            del chats_history[chat_name]
        
        if chat_name in room_ids:
            client.leave_room(room_ids[chat_name])
            del room_ids[chat_name]

        refresh_chat_list()

        if active_chat[0] == chat_name:
            if friends_list.controls:
                next_chat = friends_list.controls[0].user_name
                handle_chat_selection(next_chat)
            else:
                active_chat[0] = None
                chat_title.value = "Выберите чат"
                chat_view.controls.clear()
                right_panel_name.value = ""
                main_avatar.content = ft.Text("")
                center_panel.content.controls[0] = get_chat_header()
        
        save_chats()
        page.update()

    def open_settings(e):
        dialog = get_settings_dialog(page, on_bio_change=update_bio)
        page.overlay.clear()
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    def update_bio(new_bio):
        user_state["bio"] = new_bio

    def open_chat_settings(e):
        if active_chat[0]:
            dialog = get_chat_settings_dialog(
                page, active_chat[0], 
                on_leave=handle_abandon_chat
            )
            page.overlay.clear()
            page.overlay.append(dialog)
            dialog.open = True
            page.update()

    def open_join_room_dialog(e):
        room_id_input = ft.TextField(label="ID комнаты", hint_text="Введите ID комнаты")
        
        def join_room(e):
            if room_id_input.value:
                try:
                    room_id = int(room_id_input.value)
                    client.join_room(room_id)
                    room_name = f"Room-{room_id}"
                    room_ids[room_name] = room_id
                    
                    if room_name not in chats_history:
                        chats_history[room_name] = []
                    refresh_chat_list()
                    
                    join_dialog.open = False
                    save_chats()
                    handle_chat_selection(room_name)
                    page.update()
                except ValueError:
                    pass
        
        join_dialog = ft.AlertDialog(
            title=ft.Text("Присоединиться к комнате"),
            content=ft.Column([
                ft.Text("Введите ID комнаты для подключения:"),
                room_id_input,
            ], tight=True, spacing=15),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: (setattr(join_dialog, 'open', False), page.update())),
                ft.ElevatedButton("Присоединиться", on_click=join_room)
            ]
        )
        page.overlay.append(join_dialog)
        join_dialog.open = True
        page.update()

    def open_create_room_dialog(e):
        room_name_input = ft.TextField(label="Название комнаты")
        
        def create_room(e):
            if room_name_input.value:
                client.create_room(room_name_input.value, room_type="group")
                create_dialog.open = False
                page.update()
        
        create_dialog = ft.AlertDialog(
            title=ft.Text("Создать комнату"),
            content=ft.Column([
                ft.Text("Введите название новой комнаты:"),
                room_name_input,
            ], tight=True, spacing=15),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: (setattr(create_dialog, 'open', False), page.update())),
                ft.ElevatedButton("Создать", on_click=create_room)
            ]
        )
        page.overlay.append(create_dialog)
        create_dialog.open = True
        page.update()

    def open_send_request_dialog(e):
        username_input = ft.TextField(label="Имя пользователя")
        
        def send_request(e):
            if username_input.value:
                username = username_input.value
                if username not in pending_invitations and username not in chats_history:
                    pending_invitations.append(username)
                    client.send_friend_request(username)
                    request_dialog.open = False
                    page.update()
        
        request_dialog = ft.AlertDialog(
            title=ft.Text("Отправить запрос в друзья"),
            content=ft.Column([
                ft.Text("Введите имя пользователя:"),
                username_input,
            ], tight=True, spacing=15),
            actions=[
                ft.TextButton("Отмена", on_click=lambda _: (setattr(request_dialog, 'open', False), page.update())),
                ft.ElevatedButton("Отправить", on_click=send_request)
            ]
        )
        page.overlay.append(request_dialog)
        request_dialog.open = True
        page.update()

    # --- ЭКРАНЫ ---

    def show_messenger():
        """Показывает главный интерфейс мессенджера"""
        print(f"[MAIN] ========== show_messenger() ==========")
        print(f"[MAIN] Пользователь: {user_state['name']}")
        print(f"[MAIN] Чаты: {list(chats_history.keys())}")
        print(f"[MAIN] Сообщения: { {k: len(v) for k, v in chats_history.items()} }")
        print(f"[MAIN] Room IDs: {room_ids}")
        
        page.controls.clear()

        # Обновляем список чатов в UI
        refresh_chat_list()

        # Левая панель
        left_panel = ft.Container(
            expand=1, 
            bgcolor=ft.Colors.BLACK26,
            content=ft.Column([
                ft.Container(
                    content=ft.Row([
                        ft.Text("Чаты", size=20, weight=ft.FontWeight.BOLD),
                        ft.PopupMenuButton(
                            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                            items=[
                                ft.PopupMenuItem(
                                    content=ft.Row([
                                        ft.Icon(ft.Icons.PERSON_ADD),
                                        ft.Text("Отправить запрос в друзья")
                                    ]),
                                    on_click=open_send_request_dialog
                                ),
                                ft.PopupMenuItem(
                                    content=ft.Row([
                                        ft.Icon(ft.Icons.GROUP_ADD),
                                        ft.Text("Создать комнату")
                                    ]),
                                    on_click=open_create_room_dialog
                                ),
                                ft.PopupMenuItem(
                                    content=ft.Row([
                                        ft.Icon(ft.Icons.LOGIN),
                                        ft.Text("Присоединиться к комнате")
                                    ]),
                                    on_click=open_join_room_dialog
                                ),
                            ]
                        )
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=20
                ),
                requests_list,
                ft.Divider(height=1, color="white10"),
                friends_list if friends_list.controls else ft.Container(
                    content=ft.Text("Нет активных чатов", size=14, color="grey500", text_align=ft.TextAlign.CENTER),
                    padding=20,
                    expand=True
                ),
                ft.Container(
                    padding=15, 
                    bgcolor=ft.Colors.WHITE10,
                    content=ft.Row([
                        ft.CircleAvatar(
                            content=ft.Text(user_state["name"][:1].upper() if user_state["name"] else "?"),
                            bgcolor=ft.Colors.BLUE_GREY_800
                        ),
                        ft.Text(user_state["name"] or "Мой профиль", weight=ft.FontWeight.BOLD, expand=True),
                        ft.IconButton(ft.Icons.SETTINGS_ROUNDED, on_click=open_settings)
                    ])
                )
            ], spacing=0)
        )

        # Центральная панель
        center_content = ft.Column([
            get_chat_header(),
            chat_view if active_chat[0] else ft.Container(
                content=ft.Text("Выберите чат слева или создайте новый", size=14, color="grey500", text_align=ft.TextAlign.CENTER),
                expand=True
            ),
            ft.Container(
                padding=10,
                border=ft.Border.only(top=ft.BorderSide(1, ft.Colors.WHITE10)),
                content=ft.Row([new_message])
            ) if active_chat[0] else ft.Container()
        ], spacing=0)
        
        center_panel.content = center_content

        # Правая панель
        right_panel = ft.Container(
            expand=1, 
            bgcolor=ft.Colors.BLACK26,
            content=ft.Column([
                ft.Container(height=40),
                main_avatar,
                right_panel_name,
                ft.Text(f"@{user_state['name']}" if user_state["name"] else "", color="grey500"),
                ft.Divider(height=40, color="transparent"),
                ft.Container(
                    padding=20,
                    content=ft.Text(user_state["bio"] or "О себе", color="grey400")
                )
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER) if active_chat[0] else ft.Container()
        )

        page.add(ft.Row([left_panel, center_panel, right_panel], expand=True, spacing=0))
        render_requests()
        
        # Выбираем первый чат если есть
        if friends_list.controls and not active_chat[0]:
            handle_chat_selection(friends_list.controls[0].user_name)
        elif active_chat[0] and active_chat[0] in chats_history:
            handle_chat_selection(active_chat[0])
        
        print(f"[MAIN] ========== show_messenger() завершен ==========")

    def show_login_screen():
        page.controls.clear()
        page.add(get_auth_view(
            page,
            on_login_success=on_login_success_handler,
            on_user_set=set_user
        ))
        page.update()

    def on_login_success_handler():
        """Обработчик успешного входа (для тестового режима)"""
        print("[MAIN] on_login_success_handler()")
        if not client.running:
            client.connect()
        show_messenger()

    def set_user(name):
        print(f"[MAIN] set_user({name})")
        user_state["name"] = name
        # Загружаем чаты как только узнали имя пользователя
        load_chats()

    def on_window_close(e):
        print("[MAIN] ========== Закрытие окна ==========")
        print(f"[MAIN] Сохраняем чаты: {list(chats_history.keys())}")
        save_chats()
        client.close()
        print("[MAIN] ========== Окно закрыто ==========")

    page.on_window_close = on_window_close
    show_login_screen()


if __name__ == "__main__":
    ft.app(target=main)