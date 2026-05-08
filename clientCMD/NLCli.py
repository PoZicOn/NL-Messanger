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

    def connect(self):
        self.sock.connect((self.host, self.port))
        self.running = True
        threading.Thread(target=self._reader_loop, daemon=True).start()
        threading.Thread(target=self._console_loop, daemon=True).start()
        print("[CLIENT] Подключено к серверу.")

    def _reader_loop(self):
        while self.running:
            try:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break
                self.buffer += chunk.decode('utf-8', errors='replace')
                while '\n' in self.buffer:
                    line, self.buffer = self.buffer.split('\n', 1)
                    if line.strip():
                        try:
                            self.msg_queue.put(json.loads(line))
                        except json.JSONDecodeError:
                            pass
            except (OSError, ConnectionResetError):
                break
        self.running = False
        self.msg_queue.put({"type": "disconnect"})

    def _console_loop(self):
        while self.running:
            try:
                data = self.msg_queue.get(timeout=0.1)
                self._handle_response(data)
            except queue.Empty:
                continue

    def _handle_response(self,  data):
        with self.print_lock:
            if data.get("type") == "message":
                print(f"\n💬 [ROOM:{data['room_id']}] User {data['user_id']}: {data['text']}")
            elif data.get("status") == "success" and data.get("token"):
                self.token = data["token"]
                self.user_id = data.get("user_id")
                self._save_session()
                print(f"\n✅ Токен сохранён. User ID: {self.user_id}")
            else:
                status = data.get("status", "info")
                msg = data.get("message", "")
                print(f"\n📡 [SERVER] [{status}] {msg}")
            sys.stdout.write("> ")
            sys.stdout.flush()

    def send(self, obj: dict):
        payload = json.dumps(obj, ensure_ascii=False) + "\n"
        try:
            self.sock.sendall(payload.encode('utf-8'))
        except OSError:
            with self.print_lock:
                print("\n❌ Ошибка отправки. Соединение разорвано.")
                self.running = False

    def signup(self, username, password):
        self.send({"type": "signup", "username": username, "password": password})

    def login(self, username, password):
        self.send({"type": "login", "username": username, "password": password})

    def create_room(self, room_name):
        if not self.token:
            return self.send({"type": "error", "message": "Требуется авторизация!"})
        self.send({"type": "create_room", "token": self.token, "room_name": room_name})

    def join_room(self, room_id):
        if not self.token:
            return self.send({"type": "error", "message": "Требуется авторизация!"})
        self.send({"type": "join_room", "token": self.token, "room_id": room_id})

    def send_message(self, room_id, text):
        if not self.token:
            return self.send({"type": "error", "message": "Требуется авторизация!"})
        self.send({"type": "message", "token": self.token, "room_id": room_id, "text": text})

    def _save_session(self):
        try:
            with open(self.session_file, 'w') as f:
                json.dump({"token": self.token, "user_id": self.user_id}, f)
        except:
            pass

    def _load_session(self):
        if os.path.exists(self.session_file):
            try:
                with open(self.session_file) as f:
                    data = json.load(f)
                    self.token = data.get("token")
                    self.user_id = data.get("user_id")
            except:
                pass

    def close(self):
        self.running = False
        self.sock.close()

if __name__ == "__main__":
    client = ChatClient()
    client.connect()
    
    print("\n=== Команды ===")
    print("login <user> <pass> | signup <user> <pass>")
    print("room <name> | join <id> | msg <room_id> <text>")
    print("exit | auto_relogin (если токен истёк)")
    
    try:
        while True:
            cmd = input("> ").strip()
            if not cmd: continue
            parts = cmd.split(maxsplit=2)
            action = parts[0].lower()
            
            if action == "login" and len(parts)==3: client.login(parts[1], parts[2])
            elif action == "signup" and len(parts)==3: client.signup(parts[1], parts[2])
            elif action == "room" and len(parts)==2: client.create_room(parts[1])
            elif action == "join" and len(parts)==2: client.join_room(int(parts[1]))
            elif action == "msg" and len(parts)==3: client.send_message(int(parts[1]), parts[2])
            elif action == "exit": break
            else: print("Неверный формат команды.")
    except KeyboardInterrupt:
        pass
    finally:
        client.close()
