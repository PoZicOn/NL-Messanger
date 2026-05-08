import flet as ft
import threading


def get_auth_view(page: ft.Page, on_login_success, on_user_set=None):
    """Экран авторизации с автоматическим подключением к серверу"""
    
    print("[GUI] Инициализация экрана авторизации")
    
    # Поля ввода
    login_input = ft.TextField(label="Логин", width=300)
    password_input = ft.TextField(
        label="Пароль",
        password=True,
        can_reveal_password=True,
        width=300
    )
    error_text = ft.Text("", color="red", size=12)
    status_text = ft.Text("", color="blue", size=12)
    
    loading = False
    timer = None

    def cancel_timer():
        nonlocal timer
        if timer:
            timer.cancel()
            timer = None

    def handle_login_click(e):
        nonlocal loading, timer
        
        if loading:
            return
            
        if not login_input.value or not password_input.value:
            error_text.value = "Заполните поля для входа"
            status_text.value = ""
            page.update()
            return

        loading = True
        status_text.value = "Подключение к серверу..."
        error_text.value = ""
        page.update()
        
        client = page.network_client
        
        # Подключаемся к серверу
        if not client.running:
            if not client.connect():
                error_text.value = "Не удалось подключиться к серверу"
                status_text.value = ""
                loading = False
                page.update()
                return
        
        status_text.value = "Вход на сервер..."
        page.update()
        
        # Сохраняем имя пользователя
        if on_user_set:
            on_user_set(login_input.value)
        
        # Отправляем запрос на вход
        client.login(login_input.value, password_input.value)
        
        # Таймаут
        def timeout():
            nonlocal loading
            if loading:
                loading = False
                error_text.value = "Сервер не отвечает (таймаут 10с)"
                status_text.value = ""
                page.update()
        
        cancel_timer()
        timer = threading.Timer(10.0, timeout)
        timer.start()

    def handle_register_click(e):
        nonlocal loading, timer
        
        if loading:
            return
            
        if not login_input.value or not password_input.value:
            error_text.value = "Заполните поля для регистрации"
            status_text.value = ""
            page.update()
            return

        loading = True
        status_text.value = "Подключение к серверу..."
        error_text.value = ""
        page.update()
        
        client = page.network_client
        
        # Подключаемся к серверу
        if not client.running:
            if not client.connect():
                error_text.value = "Не удалось подключиться к серверу"
                status_text.value = ""
                loading = False
                page.update()
                return
        
        status_text.value = "Регистрация на сервере..."
        page.update()
        
        # Сохраняем имя пользователя
        if on_user_set:
            on_user_set(login_input.value)
        
        # Отправляем запрос на регистрацию
        client.signup(login_input.value, password_input.value)
        
        # Таймаут
        def timeout():
            nonlocal loading
            if loading:
                loading = False
                error_text.value = "Сервер не отвечает (таймаут 10с)"
                status_text.value = ""
                page.update()
        
        cancel_timer()
        timer = threading.Timer(10.0, timeout)
        timer.start()

    login_btn = ft.ElevatedButton(
        "Войти",
        width=300,
        on_click=handle_login_click,
        bgcolor=ft.Colors.BLUE_700,
        color=ft.Colors.WHITE
    )

    register_btn = ft.OutlinedButton(
        "Регистрация",
        width=300,
        on_click=handle_register_click
    )

    auth_content = ft.Column(
        [
            ft.Icon(ft.Icons.LOCK_PERSON_ROUNDED, size=50, color="amber"),
            ft.Text("Добро пожаловать", size=25, weight=ft.FontWeight.BOLD),
            ft.Text("Подключение к серверу автоматическое", size=12, color="grey"),
            login_input,
            password_input,
            error_text,
            status_text,
            login_btn,
            ft.Text("или", size=12, color="grey"),
            register_btn,
            ft.Divider(height=20),
            ft.Text("Сервер: 94.241.233.86:9999", size=10, color="grey"),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=15
    )

    return ft.Container(
        content=auth_content,
        expand=True,
        alignment=ft.Alignment.CENTER
    )