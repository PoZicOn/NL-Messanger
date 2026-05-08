import socket
import json
import threading
import time
import os
import sys
import queue

class ChatClient:
    def __init__(self, host="94.241.233.86", port=9999):
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.token = None
        self.user_id = None
        self.buffer = ""
        self.running = False
        self.msg_queue = queue.Queue()
        self.print_lock = threading.Lock()
        self.session_file = "client_session.json"
        self._load_session()
        self.callbacks = {
            "on_message": None,
            "on_auth_success": None,
            "on_error": None,
            "on_friend_request": None,
            "on_friend_response": None,
            "on_disconnect": None,
            "on_room_created": None
        }

    def connect(self):
        """Подключение к серверу"""
        try:
            print(f"[CLIENT] Подключение к {self.host}:{self.port}")
            self.sock.settimeout(5)  # Таймаут подключения
            self.sock.connect((self.host, self.port))
            self.sock.settimeout(None)  # Убираем таймаут для чтения
            self.running = True
            threading.Thread(target=self._reader_loop, daemon=True).start()
            threading.Thread(target=self._console_loop, daemon=True).start()
            print("[CLIENT] Подключено к серверу.")
            return True
        except Exception as e:
            print(f"[CLIENT] Ошибка подключения: {e}")
            if self.callbacks["on_error"]:
                self.callbacks["on_error"](f"Ошибка подключения: {str(e)}")
            return False

    def _reader_loop(self):
        """Чтение данных из сокета"""
        print("[CLIENT] Запущен поток чтения")
        while self.running:
            try:
                chunk = self.sock.recv(4096)
                if not chunk:
                    print("[CLIENT] Сервер закрыл соединение")
                    break
                decoded = chunk.decode('utf-8', errors='replace')
                print(f"[CLIENT] Получено: {decoded[:100]}")  # Отладка
                self.buffer += decoded
                while '\n' in self.buffer:
                    line, self.buffer = self.buffer.split('\n', 1)
                    if line.strip():
                        try:
                            data = json.loads(line)
                            print(f"[CLIENT] Распаршено: {data}")  # Отладка
                            self.msg_queue.put(data)
                        except json.JSONDecodeError as e:
                            print(f"[CLIENT] Ошибка JSON: {e} для строки: {line}")
            except (OSError, ConnectionResetError) as e:
                print(f"[CLIENT] Ошибка чтения: {e}")
                break
        self.running = False
        self.msg_queue.put({"type": "disconnect"})

    def _console_loop(self):
        """Обработка сообщений из очереди"""
        print("[CLIENT] Запущен поток обработки")
        while self.running:
            try:
                data = self.msg_queue.get(timeout=0.1)
                self._handle_response(data)
            except queue.Empty:
                continue

    def _handle_response(self, data):
        """Обработка ответов от сервера"""
        with self.print_lock:
            print(f"[CLIENT] Обработка ответа: {data}")  # Отладка
            
            msg_type = data.get("type", "")
            status = data.get("status", "")
            message = data.get("message", "")
            
            # Сообщение из комнаты
            if msg_type == "message":
                print("[CLIENT] Получено сообщение")
                if self.callbacks["on_message"]:
                    self.callbacks["on_message"](data)
            
            # Успешная авторизация или регистрация (есть токен)
            elif status == "success" and (data.get("token") or data.get("message") in ["Вход выполнен", "Регистрация успешна"]):
                print(f"[CLIENT] Успешная auth, token: {data['token']}")
                self.token = data["token"]
                self.user_id = data.get("user_id")
                self._save_session()
                if self.callbacks["on_auth_success"]:
                    self.callbacks["on_auth_success"](data)
            
            # Успешное действие (без токена - например регистрация)
            elif status == "success":
                print(f"[CLIENT] Успех: {message}")
                if self.callbacks["on_auth_success"]:
                    self.callbacks["on_auth_success"](data)
            
            # Ошибка
            elif status == "error":
                error_msg = data.get("message", "Неизвестная ошибка")
                print(f"[CLIENT] Ошибка: {error_msg}")
                if self.callbacks["on_error"]:
                    self.callbacks["on_error"](error_msg)
            
            # Запрос в друзья
            elif msg_type == "friend_request":
                print(f"[CLIENT] Запрос в друзья: {data}")
                if self.callbacks["on_friend_request"]:
                    self.callbacks["on_friend_request"](data)
            
            # Ответ на запрос в друзья
            elif msg_type == "friend_response":
                print(f"[CLIENT] Ответ на запрос: {data}")
                if self.callbacks["on_friend_response"]:
                    self.callbacks["on_friend_response"](data)
            
            # Комната создана
            elif msg_type == "room_created":
                print(f"[CLIENT] Комната создана: {data}")
                if self.callbacks["on_room_created"]:
                    self.callbacks["on_room_created"](data)
            
            # Отключение
            elif msg_type == "disconnect":
                print("[CLIENT] Отключение")
                if self.callbacks["on_disconnect"]:
                    self.callbacks["on_disconnect"]()
            
            # Любой другой ответ
            else:
                print(f"[CLIENT] Другой ответ: {data}")
                if self.callbacks["on_auth_success"]:
                    # Пробуем вызвать on_auth_success для любых успешных ответов
                    if status == "success" or "success" in str(data).lower():
                        self.callbacks["on_auth_success"](data)

    def send(self, obj: dict):
        """Отправка данных на сервер"""
        payload = json.dumps(obj, ensure_ascii=False) + "\n"
        print(f"[CLIENT] Отправка: {payload[:100]}")  # Отладка
        try:
            self.sock.sendall(payload.encode('utf-8'))
            print("[CLIENT] Отправлено успешно")
        except OSError as e:
            print(f"[CLIENT] Ошибка отправки: {e}")
            with self.print_lock:
                if self.callbacks["on_error"]:
                    self.callbacks["on_error"]("Ошибка отправки. Соединение разорвано.")
                self.running = False

    def signup(self, username, password):
        """Регистрация нового пользователя"""
        print(f"[CLIENT] Регистрация: {username}")
        self.send({"type": "signup", "username": username, "password": password})

    def login(self, username, password):
        """Вход в систему"""
        print(f"[CLIENT] Вход: {username}")
        self.send({"type": "login", "username": username, "password": password})

    def create_room(self, room_name, room_type="private"):
        """Создание комнаты (чата)"""
        if not self.token:
            if self.callbacks["on_error"]:
                self.callbacks["on_error"]("Требуется авторизация!")
            return
        self.send({
            "type": "create_room",
            "token": self.token,
            "room_name": room_name,
            "room_type": room_type
        })

    def join_room(self, room_id):
        """Присоединение к комнате"""
        if not self.token:
            return
        self.send({"type": "join_room", "token": self.token, "room_id": room_id})

    def leave_room(self, room_id):
        """Выход из комнаты"""
        if not self.token:
            return
        self.send({"type": "leave_room", "token": self.token, "room_id": room_id})

    def send_message(self, room_id, text, file_path=None):
        """Отправка сообщения в комнату"""
        if not self.token:
            return
        msg_data = {
            "type": "message",
            "token": self.token,
            "room_id": room_id,
            "text": text
        }
        if file_path:
            msg_data["file_path"] = file_path
        self.send(msg_data)

    def send_friend_request(self, username):
        """Отправка запроса в друзья"""
        if not self.token:
            return
        self.send({"type": "friend_request", "token": self.token, "username": username})

    def respond_friend_request(self, username, accept=True):
        """Ответ на запрос в друзья"""
        if not self.token:
            return
        self.send({
            "type": "friend_response",
            "token": self.token,
            "username": username,
            "accept": accept
        })

    def _save_session(self):
        """Сохранение сессии в файл"""
        try:
            with open(self.session_file, 'w') as f:
                json.dump({"token": self.token, "user_id": self.user_id}, f)
            print(f"[CLIENT] Сессия сохранена: {self.session_file}")
        except Exception as e:
            print(f"[CLIENT] Ошибка сохранения сессии: {e}")

    def _load_session(self):
        """Загрузка сессии из файла"""
        if os.path.exists(self.session_file):
            try:
                with open(self.session_file) as f:
                    data = json.load(f)
                    self.token = data.get("token")
                    self.user_id = data.get("user_id")
                print(f"[CLIENT] Сессия загружена: token={self.token}, user_id={self.user_id}")
            except Exception as e:
                print(f"[CLIENT] Ошибка загрузки сессии: {e}")

    def close(self):
        """Закрытие соединения"""
        self.running = False
        try:
            self.sock.close()
        except:
            pass