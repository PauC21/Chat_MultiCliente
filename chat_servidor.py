import socket
import threading
import datetime
import os

HOST = 'localhost'   # o '0.0.0.0' si quieres aceptar conexiones desde otras máquinas
PORT = 6000

# Archivo donde guardamos usuarios (username:password por línea)
USERS_FILE = "users.txt"
# Archivo de log de chat
LOG_FILE = "chat_log.txt"

# Estructuras globales
clientes = []  # lista de (conn, addr)
conn_to_user = {}  # conn -> username

clientes_lock = threading.Lock()
log_lock = threading.Lock()
users_lock = threading.Lock()

def cargar_usuarios():
    """Carga usuarios desde USERS_FILE en un dict {username: password}"""
    usuarios = {}
    if not os.path.exists(USERS_FILE):
        # crear con usuario por defecto
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            f.write("admin:admin\n")
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or ":" not in line:
                continue
            u, p = line.split(":", 1)
            usuarios[u] = p
    return usuarios

def verificar_credenciales(username, password, usuarios):
    return usuarios.get(username) == password

def log_message(text):
    """Añade una línea con timestamp al archivo de log"""
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {text}\n"
    with log_lock:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line)

def retransmitir(mensaje, origen_conn=None):
    """Envía un mensaje a todos los clientes conectados (opcionalmente omite el origen)."""
    with clientes_lock:
        for conn, addr in list(clientes):
            try:
                # evitar enviar al origen si queremos (pero aquí lo reenviamos también para que cliente lo vea)
                conn.sendall(mensaje.encode('utf-8'))
            except Exception as e:
                # fallo al enviar -> limpiar esa conexión
                try:
                    clientes.remove((conn, addr))
                except ValueError:
                    pass
                conn_to_user.pop(conn, None)
                try:
                    conn.close()
                except:
                    pass

def manejar_cliente(conn, addr, usuarios):
    print(f"Cliente conectado: {addr}")
    try:
        # Paso 1: solicitar autenticación
        conn.sendall("AUTH_REQUIRED\n".encode('utf-8'))
        # Esperar credenciales en formato: AUTH username password
        datos = conn.recv(1024).decode('utf-8').strip()
        if not datos:
            conn.sendall("AUTH_FAIL No se recibieron credenciales.\n".encode('utf-8'))
            return

        if not datos.startswith("AUTH "):
            conn.sendall("AUTH_FAIL Formato inválido. Use: AUTH <usuario> <contraseña>\n".encode('utf-8'))
            return

        try:
            _, username, password = datos.split(" ", 2)
        except ValueError:
            conn.sendall("AUTH_FAIL Formato inválido. Use: AUTH <usuario> <contraseña>\n".encode('utf-8'))
            return

        if not verificar_credenciales(username, password, usuarios):
            conn.sendall("AUTH_FAIL Credenciales inválidas.\n".encode('utf-8'))
            return

        # usuario autenticado
        conn_to_user[conn] = username
        conn.sendall(f"AUTH_OK Bienvenido {username}!\n".encode('utf-8'))
        log_message(f"SYSTEM: Usuario autenticado {username} desde {addr}")
        retransmitir(f"SYSTEM: {username} se ha unido al chat.\n")

        # Ciclo de recepción de mensajes
        while True:
            try:
                mensaje = conn.recv(4096).decode('utf-8')
                if not mensaje:
                    # conexión cerrada por el cliente
                    break
                mensaje = mensaje.strip()
                if not mensaje:
                    continue

                # Soportar comandos especiales por parte del cliente
                if mensaje.lower() in ("/quit", "/exit"):
                    conn.sendall("BYE Adiós.\n".encode('utf-8'))
                    break

                username = conn_to_user.get(conn, "desconocido")
                texto = f"{username}: {mensaje}"
                print(f"{addr} [{username}]: {mensaje}")
                log_message(texto)
                # reenviar a todos (incluyendo al propio emisor para que lo vea)
                retransmitir(texto + "\n", origen_conn=conn)

            except Exception as e:
                print(f"Error manejando cliente {addr}: {e}")
                break

    finally:
        # limpieza al cerrar conexión
        usuario = conn_to_user.pop(conn, None)
        with clientes_lock:
            try:
                # eliminar la tupla (conn, addr) si existe
                clientes.remove((conn, addr))
            except ValueError:
                pass
        try:
            conn.close()
        except:
            pass
        if usuario:
            print(f"{usuario} desconectado {addr}")
            log_message(f"SYSTEM: {usuario} se desconectó ({addr})")
            retransmitir(f"SYSTEM: {usuario} se ha ido del chat.\n")

def aceptar_conexiones():
    usuarios = cargar_usuarios()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen()
        print(f"Servidor de chat en {HOST}:{PORT}")
        print("Usuarios cargados:", ", ".join(usuarios.keys()))
        while True:
            try:
                conn, addr = s.accept()
                with clientes_lock:
                    clientes.append((conn, addr))
                # manejar cliente en hilo
                threading.Thread(target=manejar_cliente, args=(conn, addr, usuarios), daemon=True).start()
            except KeyboardInterrupt:
                print("Servidor detenido por teclado.")
                break
            except Exception as e:
                print("Error aceptando conexiones:", e)

if __name__ == "__main__":
    aceptar_conexiones()
