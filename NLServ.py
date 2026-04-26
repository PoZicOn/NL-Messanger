import socket
import threading
import json
import os

def handle_client(conn, addr):
    #Поток для каждого клиента
    authorized = False
    
    conn.sendall(b'Connected\n')
    with conn:
        while True:
            data = conn.recv(1024)
            if not data:
                break
            mess = data.decode('utf-8', errors='ignore').strip()
            
                      
            try:
                    # Пытаемся превратить в JSON
                js_data = json.loads(mess)
                    # Если сработало — это JSON
                print(f"[SERVER]  [{addr}] ПОЛУЧЕН JSON: {js_data}", flush=True)
                    # Здесь можно работать с js_data["key"]
                conn.sendall(b"Server: JSON received\n")
                json_as_text = json.dumps(js_data, ensure_ascii=False)
                
                conn.sendall(f"Server received your JSON: {json_as_text}\n".encode('utf-8'))  # Здесь можно работать с js_data["key"]
                    
                    
            except json.JSONDecodeError:
                print(f"[SERVER]  Пользователь {addr} написал: {mess}")
                response = f"your message: {mess}\n"
                conn.sendall(response.encode())      
    print(f"[SERVER]  [ЗАВЕРШЕНО] Поток для {addr} закрыт", flush=True)

def start_server(host='0.0.0.0', port=228, keyword='abc'):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, port))
        sock.listen()
        print(f"Сервер запущен на {host}:{port}")
        
        while True:
            print(f"[SERVER]  Ждём подключения...")
            
            conn, addr = sock.accept()
            print(f"[SERVER]  Подключился клиент:{addr}")
            
            thr = threading.Thread(target=handle_client, args=(conn, addr))
            thr.daemon = True
            thr.start()
            
#начало программы

print("|   NL: selfhosted messanger   |")
keyword = 'abc'
appstat = 'ON'
serverstat = 'OFF'

if __name__ == "__main__":
    server_thr = threading.Thread(target=start_server, daemon=True)
    server_thr.start()
    print("Сервер запущен\n")
    
