import socket
import threading
import json
import bcrypt
import sqlite3
import secrets
import time
import sys
from collections import defaultdict
from dbutils.pooled_db import PooledDB

db_pool = None
room_clients = defaultdict(list)  
conn_rooms = defaultdict(list)   
state_lock = threading.Lock()    
server_running = False
server_sock = None
conf = {}
MAX_BUFFER = 65536 


def init_db():
    with db_pool.connection() as conn:
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            token TEXT,
            token_expiry REAL
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_name TEXT UNIQUE NOT NULL,
            creator_id INTEGER,
            FOREIGN KEY(creator_id) REFERENCES users(id)
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS room_members (
            room_id INTEGER,
            user_id INTEGER,
            PRIMARY KEY (room_id, user_id),
            FOREIGN KEY(room_id) REFERENCES rooms(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(room_id) REFERENCES rooms(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )''')
        conn.commit()


def send_json(conn, obj: dict):
    try:
        conn.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode('utf-8'))
    except (OSError, BrokenPipeError):
        pass

def stream_json(conn):
    buffer = ""
    while True:
        try:
            chunk = conn.recv(4096)
            if not chunk:
                break
            buffer += chunk.decode('utf-8', errors='replace')
            if len(buffer) > MAX_BUFFER:
                buffer = buffer[-1024:] 
                continue
        except OSError:
            break

        while True:
            start = buffer.find('{')
            if start == -1:
                buffer = ""
                break

            depth = 0
            in_str = False
            escape = False
            end = -1

            for i in range(start, len(buffer)):
                ch = buffer[i]
                if escape:
                    escape = False
                    continue
                if ch == '\\':
                    escape = True
                    continue
                if ch == '"':
                    in_str = not in_str
                elif not in_str:
                    if ch == '{':
                        depth += 1
                    elif ch == '}':
                        depth -= 1
                        if depth == 0:
                            end = i + 1
                            break

            if end != -1:
                json_str = buffer[start:end]
                try:
                    yield json.loads(json_str)
                except json.JSONDecodeError:
                    pass
                buffer = buffer[end:]
            else:
                break

def validate_token(db_conn, token: str) -> tuple | None:
    cur = db_conn.cursor()
    cur.execute("SELECT id, username, token_expiry FROM users WHERE token=?", (token,))
    row = cur.fetchone()
    if not row or time.time() > row[2]:
        return None
    uid, uname, _ = row
    new_expiry = time.time() + 86400
    cur.execute("UPDATE users SET token_expiry=? WHERE id=?", (new_expiry, uid))
    db_conn.commit()
    return uid, uname

def cleanup_conn(conn):
    with state_lock:
        for rid in list(conn_rooms.get(conn, [])):
            if conn in room_clients[rid]:
                room_clients[rid].remove(conn)
            if not room_clients[rid]:
                del room_clients[rid]
        conn_rooms.pop(conn, None)
    try:
        conn.close()
    except:
        pass


def handle_signup(conn,  data):
    username = data.get("username")
    password = data.get("password")
    if not username or not password:
        return send_json(conn, {"status": "error", "message": "username и password обязательны"})

    with db_pool.connection() as db_conn:
        cur = db_conn.cursor()
        cur.execute("SELECT id FROM users WHERE username=?", (username,))
        if cur.fetchone():
            return send_json(conn, {"status": "error", "message": "Имя пользователя занято"})

        pwd_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        token = secrets.token_hex(32)
        expiry = time.time() + 86400
        cur.execute("INSERT INTO users (username, password_hash, token, token_expiry) VALUES (?, ?, ?, ?)",
                    (username, pwd_hash, token, expiry))
        db_conn.commit()
        send_json(conn, {"status": "success", "message": "Регистрация успешна", "token": token, "user_id": cur.lastrowid})

def handle_login(conn, data):
    username = data.get("username")
    password = data.get("password")
    if not username or not password:
        return send_json(conn, {"status": "error", "message": "username и password обязательны"})

    with db_pool.connection() as db_conn:
        cur = db_conn.cursor()
        cur.execute("SELECT id, password_hash FROM users WHERE username=?", (username,))
        row = cur.fetchone()
        if not row:
            return send_json(conn, {"status": "error", "message": "Пользователь не найден"})
        
        uid, pwd_hash = row
        if not bcrypt.checkpw(password.encode('utf-8'), pwd_hash.encode('utf-8')):
            return send_json(conn, {"status": "error", "message": "Неверный пароль"})

        token = secrets.token_hex(32)
        expiry = time.time() + 86400
        cur.execute("UPDATE users SET token=?, token_expiry=? WHERE id=?", (token, expiry, uid))
        db_conn.commit()
        send_json(conn, {"status": "success", "message": "Вход выполнен", "token": token, "user_id": uid})

def handle_create_room(conn, user_id: int, data):
    room_name = data.get("room_name")
    if not room_name:
        return send_json(conn, {"status": "error", "message": "room_name обязателен"})

    with db_pool.connection() as db_conn:
        cur = db_conn.cursor()
        cur.execute("SELECT id FROM rooms WHERE room_name=?", (room_name,))
        if cur.fetchone():
            return send_json(conn, {"status": "error", "message": "Комната уже существует"})

        cur.execute("INSERT INTO rooms (room_name, creator_id) VALUES (?, ?)", (room_name, user_id))
        room_id = cur.lastrowid
        cur.execute("INSERT INTO room_members (room_id, user_id) VALUES (?, ?)", (room_id, user_id))
        db_conn.commit()

    with state_lock:
        room_clients[room_id].append(conn)
        conn_rooms[conn].append(room_id)
    send_json(conn, {"status": "success", "message": "Комната создана", "room_id": room_id})

def handle_join_room(conn, user_id: int, data):
    room_id = data.get("room_id")
    if not room_id:
        return send_json(conn, {"status": "error", "message": "room_id обязателен"})

    with db_pool.connection() as db_conn:
        cur = db_conn.cursor()
        cur.execute("INSERT OR IGNORE INTO room_members (room_id, user_id) VALUES (?, ?)", (room_id, user_id))
        db_conn.commit()

    with state_lock:
        if conn not in room_clients.get(room_id, []):
            room_clients[room_id].append(conn)
        if room_id not in conn_rooms[conn]:
            conn_rooms[conn].append(room_id)
    send_json(conn, {"status": "success", "message": "Вы вошли в комнату"})

def handle_message(conn, user_id: int, data):
    room_id = data.get("room_id")
    text = data.get("text")
    if not room_id or not text:
        return send_json(conn, {"status": "error", "message": "room_id и text обязательны"})

    with db_pool.connection() as db_conn:
        cur = db_conn.cursor()
        cur.execute("SELECT 1 FROM room_members WHERE room_id=? AND user_id=?", (room_id, user_id))
        if not cur.fetchone():
            return send_json(conn, {"status": "error", "message": "Вы не участник этой комнаты"})

        cur.execute("INSERT INTO messages (room_id, user_id, message) VALUES (?, ?, ?)", (room_id, user_id, text))
        db_conn.commit()

    msg_obj = {"type": "message", "room_id": room_id, "user_id": user_id, "text": text, "timestamp": time.time()}
    msg_bytes = (json.dumps(msg_obj, ensure_ascii=False) + "\n").encode('utf-8')

    with state_lock:
        targets = list(room_clients.get(room_id, []))
    dead_conns = []
    for target in targets:
        if target != conn:
            try:
                target.sendall(msg_bytes)
            except (OSError, BrokenPipeError):
                dead_conns.append(target)
    
    if dead_conns:
        with state_lock:
            for dead in dead_conns:
                if conn in room_clients.get(room_id, []):
                    room_clients[room_id].remove(dead)
    send_json(conn, {"status": "success", "message": "Сообщение отправлено"})


def handle_client(conn, addr):
    print(f"[SERVER] Новый клиент: {addr}")
    send_json(conn, {"status": "info", "message": "Подключено. Отправляйте JSON."})
    
    try:
        for js_data in stream_json(conn):
            if not isinstance(js_data, dict):
                send_json(conn, {"status": "error", "message": "Ожидается JSON объект"})
                continue

            req_type = js_data.get("type")
            if not req_type:
                send_json(conn, {"status": "error", "message": "Поле 'type' обязательно"})
                continue

            user_id = None
            if req_type not in ("signup", "login"):
                token = js_data.get("token")
                if not token:
                    send_json(conn, {"status": "error", "message": "Требуется token"})
                    continue
                
                with db_pool.connection() as db_conn:
                    auth = validate_token(db_conn, token)
                    if not auth:
                        send_json(conn, {"status": "error", "message": "Токен недействителен или истёк"})
                        continue
                    user_id = auth[0]

            match req_type:
                case "signup": handle_signup(conn, js_data)
                case "login": handle_login(conn, js_data)
                case "create_room": handle_create_room(conn, user_id, js_data)
                case "join_room": handle_join_room(conn, user_id, js_data)
                case "message": handle_message(conn, user_id, js_data)
                case _: send_json(conn, {"status": "error", "message": "Неизвестный тип запроса"})

    except Exception as e:
        print(f"[SERVER] Ошибка в потоке {addr}: {e}")
    finally:
        cleanup_conn(conn)
        print(f"[SERVER] Клиент {addr} отключился")

def start_server(host: str, port: int):
    global server_sock, server_running
    server_running = True
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_sock:
        server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_sock.bind((host, port))
        server_sock.listen(128)
        server_sock.settimeout(1.0)
        print(f"[SERVER] Запущен на {host}:{port}")

        while server_running:
            try:
                conn, addr = server_sock.accept()
                threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
            except socket.timeout:
                continue
            except OSError:
                if server_running:
                    print("[SERVER] Сокет закрыт. Завершение.")
                break
        print("[SERVER] Остановлен")

def stop_server():
    global server_running, server_sock
    server_running = False
    if server_sock:
        try:
            server_sock.close()
        except:
            pass

def app_run():
    global conf, db_pool
    if not conf:
        print("Ошибка: conf.json не загружен")
        return

    db_pool = PooledDB(
        creator=sqlite3,
        mincached=2,
        maxcached=10,
        maxshared=0, 
        blocking=True,
        database=conf.get("db_path", "mess.db"),
        check_same_thread=False
    )
    init_db()

    server_thr = None
    try:
        while True:
            status = "Run" if (server_thr and server_thr.is_alive()) else "Stopped"
            print(f"\nСтатус сервера: {status}")
            cmd = input("Команды: start, stop, exit\nВаша команда: ").strip().lower()
            
            match cmd:
                case "start":
                    if server_thr and server_thr.is_alive():
                        print("Сервер уже запущен.")
                    else:
                        server_thr = threading.Thread(target=start_server, args=(conf["hostIP"], conf["port"]), daemon=True)
                        server_thr.start()
                        print("Сервер запускается...")
                case "stop":
                    stop_server()
                    if server_thr:
                        server_thr.join(timeout=2)
                    print("Сервер остановлен.")
                case "exit":
                    stop_server()
                    sys.exit()
                case _:
                    print("Неизвестная команда.")
    except KeyboardInterrupt:
        stop_server()
        print("\nПрервано пользователем. Выход.")
        sys.exit()

if __name__ == "__main__":
    try:
        with open('conf.json', 'r', encoding='utf-8') as f:
            conf = json.load(f)
    except FileNotFoundError:
        print("Файл conf.json не найден. Создайте его перед запуском.")
        sys.exit(1)
    except json.JSONDecodeError:
        print("Ошибка в формате conf.json")
        sys.exit(1)
    app_run()