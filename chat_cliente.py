import socket
import threading
import getpass

HOST = 'localhost'
PORT = 6000

def recibir(sock):
    """Hilo que imprime todo lo que llega desde el servidor"""
    while True:
        try:
            data = sock.recv(4096).decode('utf-8')
            if not data:
                print("Conexión cerrada por el servidor.")
                break
            # Mostrar mensajes tal cual (el servidor orquesta prefijos)
            print("\n" + data.strip())
        except Exception:
            print("Error recibiendo datos. Conexión terminada.")
            break

def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        # Esperar mensaje de servidor (podría pedir AUTH)
        inicio = s.recv(1024).decode('utf-8')
        if inicio.startswith("AUTH_REQUIRED"):
            print("Servidor solicita autenticación.")
            username = input("Usuario: ")
            # getpass evita mostrar la contraseña en pantalla
            password = getpass.getpass("Contraseña: ")
            auth_msg = f"AUTH {username} {password}"
            s.sendall(auth_msg.encode('utf-8'))

            respuesta = s.recv(1024).decode('utf-8')
            if respuesta.startswith("AUTH_FAIL"):
                print("Autenticación fallida:", respuesta[len("AUTH_FAIL "):].strip())
                return
            elif respuesta.startswith("AUTH_OK"):
                print(respuesta[len("AUTH_OK "):].strip())
            else:
                print("Respuesta inesperada del servidor:", respuesta)
                return
        else:
            # si el servidor no pidió auth (compatibilidad), colocarlo de todas formas
            print(inicio.strip())

        # lanzar hilo receptor
        threading.Thread(target=recibir, args=(s,), daemon=True).start()

        # loop para enviar mensajes
        try:
            while True:
                msg = input("Escribe mensaje (o /quit para salir): ").strip()
                if not msg:
                    continue
                s.sendall(msg.encode('utf-8'))
                if msg.lower() in ("/quit", "/exit"):
                    break
        except KeyboardInterrupt:
            try:
                s.sendall("/quit".encode('utf-8'))
            except:
                pass
            print("Saliendo...")

if __name__ == "__main__":
    main()
