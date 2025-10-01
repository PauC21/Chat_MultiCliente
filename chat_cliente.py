# chat_cliente.py
import socket
import threading
import tkinter as tk
from tkinter import scrolledtext, messagebox

# Valores por defecto
DEFAULT_HOST = 'localhost'
DEFAULT_PORT = 6000

class ChatClientGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Chat Cliente (GUI)")
        self.sock = None
        self.receiver_thread = None
        self.connected = False

        #conexión / autenticación
        top = tk.Frame(root)
        top.pack(padx=8, pady=6, fill='x')

        tk.Label(top, text="Host:").grid(row=0, column=0, sticky='w')
        self.host_entry = tk.Entry(top, width=15)
        self.host_entry.insert(0, DEFAULT_HOST)
        self.host_entry.grid(row=0, column=1, sticky='w')

        tk.Label(top, text="Puerto:").grid(row=0, column=2, sticky='w', padx=(8,0))
        self.port_entry = tk.Entry(top, width=6)
        self.port_entry.insert(0, str(DEFAULT_PORT))
        self.port_entry.grid(row=0, column=3, sticky='w')

        tk.Label(top, text="Usuario:").grid(row=1, column=0, sticky='w', pady=(6,0))
        self.user_entry = tk.Entry(top, width=15)
        self.user_entry.grid(row=1, column=1, sticky='w', pady=(6,0))

        tk.Label(top, text="Contraseña:").grid(row=1, column=2, sticky='w', padx=(8,0), pady=(6,0))
        self.pass_entry = tk.Entry(top, width=12, show="*")
        self.pass_entry.grid(row=1, column=3, sticky='w', pady=(6,0))

        self.connect_btn = tk.Button(top, text="Conectar", command=self.on_connect_clicked)
        self.connect_btn.grid(row=0, column=4, rowspan=2, padx=(10,0), sticky='ns')

        # --- area de mensajes ---
        self.text_area = scrolledtext.ScrolledText(root, wrap=tk.WORD, height=20, state='disabled')
        self.text_area.pack(padx=8, pady=(6,0), fill='both', expand=True)

        #: entrada de mensaje
        bottom = tk.Frame(root)
        bottom.pack(padx=8, pady=6, fill='x')
        self.msg_entry = tk.Entry(bottom)
        self.msg_entry.pack(side='left', fill='x', expand=True)
        self.msg_entry.bind("<Return>", lambda e: self.send_message())

        self.send_btn = tk.Button(bottom, text="Enviar", width=10, command=self.send_message, state='disabled')
        self.send_btn.pack(side='left', padx=(6,0))

        self.quit_btn = tk.Button(bottom, text="Salir", width=8, command=self.on_quit)
        self.quit_btn.pack(side='left', padx=(6,0))

        # Al cerrar la ventana
        self.root.protocol("WM_DELETE_WINDOW", self.on_quit)

    # --- utilidades de GUI ---
    def append_text(self, text):
        """Inserta texto en el scrolledtext de forma segura"""
        self.text_area.configure(state='normal')
        self.text_area.insert(tk.END, text + "\n")
        self.text_area.see(tk.END)
        self.text_area.configure(state='disabled')

    def set_connected_state(self, connected):
        """Habilita/deshabilita widgets según estado de conexión"""
        self.connected = connected
        if connected:
            self.connect_btn.configure(text="Conectado", state='disabled')
            self.send_btn.configure(state='normal')
            self.host_entry.configure(state='disabled')
            self.port_entry.configure(state='disabled')
            self.user_entry.configure(state='disabled')
            self.pass_entry.configure(state='disabled')
        else:
            self.connect_btn.configure(text="Conectar", state='normal')
            self.send_btn.configure(state='disabled')
            self.host_entry.configure(state='normal')
            self.port_entry.configure(state='normal')
            self.user_entry.configure(state='normal')
            self.pass_entry.configure(state='normal')

    # --- conexión y autenticación ---
    def on_connect_clicked(self):
        if self.connected:
            return
        host = self.host_entry.get().strip()
        port_text = self.port_entry.get().strip()
        user = self.user_entry.get().strip()
        password = self.pass_entry.get().strip()

        if not host or not port_text or not user:
            messagebox.showwarning("Faltan datos", "Completa host, puerto y usuario.")
            return

        try:
            port = int(port_text)
        except ValueError:
            messagebox.showerror("Puerto inválido", "El puerto debe ser un número.")
            return

        # Hacer la conexión y autenticación en hilo para no bloquear la GUI
        threading.Thread(target=self.do_connect, args=(host, port, user, password), daemon=True).start()

    def do_connect(self, host, port, user, password):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((host, port))
            self.sock = s
            # esperar el mensaje inicial del servidor
            inicio = s.recv(1024).decode('utf-8')
            if inicio.startswith("AUTH_REQUIRED"):
                # enviar credenciales en el mismo formato que el cliente original
                auth_msg = f"AUTH {user} {password}"
                s.sendall(auth_msg.encode('utf-8'))
                respuesta = s.recv(1024).decode('utf-8')
                if respuesta.startswith("AUTH_FAIL"):
                    # mostrar fallo y cerrar socket
                    self.sock.close()
                    self.sock = None
                    self.text_area.after(0, self.append_text, "Autenticación fallida: " + respuesta[len("AUTH_FAIL "):].strip())
                    return
                elif respuesta.startswith("AUTH_OK"):
                    self.text_area.after(0, self.append_text, respuesta[len("AUTH_OK "):].strip())
                else:
                    self.text_area.after(0, self.append_text, "Respuesta inesperada del servidor: " + respuesta.strip())
                    self.sock.close()
                    self.sock = None
                    return
            else:
                # compatibilidad: si el servidor no pidió auth
                self.text_area.after(0, self.append_text, inicio.strip())

            # estado conectado
            self.text_area.after(0, self.set_connected_state, True)
            # iniciar hilo receptor
            self.receiver_thread = threading.Thread(target=self.recibir_loop, args=(s,), daemon=True)
            self.receiver_thread.start()

        except Exception as e:
            self.text_area.after(0, self.append_text, f"Error conectando: {e}")
            if self.sock:
                try:
                    self.sock.close()
                except:
                    pass
                self.sock = None

    # --- recepción de mensajes ---
    def recibir_loop(self, sock):
        try:
            while True:
                data = sock.recv(4096).decode('utf-8')
                if not data:
                    # servidor cerró conexión
                    self.text_area.after(0, self.append_text, "Conexión cerrada por el servidor.")
                    break
                # mostrar mensaje en la GUI (usar after para hilo-safe)
                for linea in data.splitlines():
                    self.text_area.after(0, self.append_text, linea)
        except Exception as e:
            self.text_area.after(0, self.append_text, f"Error recibiendo datos: {e}")
        finally:
            # limpiar estado
            if self.sock:
                try:
                    self.sock.close()
                except:
                    pass
            self.sock = None
            self.text_area.after(0, self.set_connected_state, False)

    # --- envío de mensajes ---
    def send_message(self):
        if not self.sock:
            messagebox.showwarning("No conectado", "Conéctate antes de enviar mensajes.")
            return
        msg = self.msg_entry.get().strip()
        if not msg:
            return
        try:
            self.sock.sendall(msg.encode('utf-8'))
            # opcional: limpiar entrada (el servidor también reenviará el mensaje para que aparezca en el chat)
            self.msg_entry.delete(0, tk.END)
            # si es comando de salida, cerrar localmente
            if msg.lower() in ("/quit", "/exit"):
                # dejar que el hilo receptor cierre la conexión
                pass
        except Exception as e:
            messagebox.showerror("Error enviando", f"No se pudo enviar el mensaje: {e}")
            try:
                self.sock.close()
            except:
                pass
            self.sock = None
            self.set_connected_state(False)

    # --- manejo de cierre ---
    def on_quit(self):
        # intentar avisar al servidor con /quit
        try:
            if self.sock:
                try:
                    self.sock.sendall("/quit".encode('utf-8'))
                except:
                    pass
                try:
                    self.sock.close()
                except:
                    pass
                self.sock = None
        finally:
            self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ChatClientGUI(root)
    root.mainloop()
