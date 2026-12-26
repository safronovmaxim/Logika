from customtkinter import *
import base64
import io
import os
from socket import *
from threading import *
from PIL import Image, ImageDraw
from tkinter import filedialog, END

HOST = 'localhost'
PORT = 8080
MAX_IMAGE_SIZE = 10 * 1024 * 1024




class MainWindow(CTk):
    def __init__(self):
        super().__init__()
        self.geometry("700x500")
        self.username = "Гість"
        self.grid_columnconfigure(1,weight=1)
        self.grid_rowconfigure(0,weight=1)
        self.sock = None
        self.connected = False
        self.closing = False
        # Блокує одночасне надсилання даних через сокет із різних потоків
        self.send_lock = Lock()

        self.images = []

        self.user_avatars = {}
        self.avatar_pil = None
        self.avatar_image = None
        self.create_default_avatar()

        self.menu_width = 45
        self.menu_target = 45
        self.menu_open = False
        self.menu = CTkFrame(self, width=45)
        self.menu.grid(row = 0, column = 0,rowspan = 2, sticky = "ns")

        self.menu.grid_propagate(0)
        self.menu_button = CTkButton(self.menu, text="",
                                     width=35,
                                     command=self.toggle_menu
                                     )
        self.menu_button.pack(pady =5)
        self.name_label = CTkLabel(self.menu,text="Ваше імя:")
        self.name_input = CTkEntry(self.menu)
        self.name_input.insert(0,self.username)

        self.save_button = CTkButton(self.menu,
                                     text="Зберегти",
                                     command = self.save_name
                                     )
        self.avatar_label = CTkLabel(
            self.menu,
            text="Аватарка:",
        )

        self.avatar_preview = CTkLabel(
            self.menu,
            text=""
        )

        self.avatar_button = CTkButton(
            self.menu,
            text="Вибрати аватарку",
            command=self.choose_avatar
        )

        self.chat = CTkScrollableFrame(self)
        self.chat.grid(row=0,column = 1,sticky = "nsew",
                       padx = 10,pady=10)


        self.bottom = CTkFrame(self)
        self.bottom.grid(row=1,column=1,sticky="ew",
                         padx=10,pady=10)
        self.bottom.grid_columnconfigure(0,weight=1)
        self.message_input = CTkEntry(self.bottom,
                                     placeholder_text="Введіть повіддомлення:")
        self.message_input.grid(row=0,column=0,sticky="ew",
                               padx=5,pady=5)
        self.message_input.bind("",self.send_on_enter)
        self.image_button = CTkButton(self.bottom,
                                      text="📷",
                                      width=35,
                                      command=self.open_and_send_image
                                      )
        self.image_button.grid(row=0, column=1, padx=5)

        self.send_button = CTkButton(self.bottom,text=">",width=45,
                                     command=self.send_message
                                     )
        self.send_button.grid(row=0,column=2,padx=5)

        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.connect_to_server()

    def add_message(self, author, text="", image=None):
        message = CTkFrame(self.chat)
        message.pack(fill='x', padx=5, pady=5)

        # Вибираємо аватарку автора
        if author == self.username:
            avatar = self.avatar_image
        else:
            avatar = self.user_avatars.get(author, self.avatar_image)

        # Відображаємо аватарку
        CTkLabel(
            message,
            image=avatar,
            text=""
        ).pack(side="left", padx=8, pady=5)

        # Блок з ім'ям та текстом
        content = CTkFrame(message)
        content.pack(side="left", fill="x", expand=True)

        CTkLabel(
            content,
            text=author + ":",
            font=("Arial", 13, "bold")
        ).pack(anchor="w", padx=8, pady=(5, 0))

        CTkLabel(
            content,
            text=text,
            wraplength=500
        ).pack(anchor="w", padx=8, pady=(0, 5))

        if image:
            self.images.append(image)
            CTkLabel(message,
                     image=image,
                     text="").pack(anchor="w", padx=8, pady=5)

        self.chat._parent_canvas.yview_moveto(1.0)

    def send_message(self):
        text = self.message_input.get().strip()
        if text:
            self.add_message(self.username, text)
            self.message_input.delete(0, "end")

    def send_on_enter(self, event):
        self.send_message()
        return "break"

    def save_name(self):
        name = self.name_input.get().strip()
        if name:
            self.username = name

    def toggle_menu(self):
        self.menu_open = not self.menu_open
        if self.menu_open:
            self.menu_target = 220
            self.name_label.pack(pady=(15, 5))
            self.name_input.pack(padx=10, pady=5)
            self.save_button.pack(padx=10, pady=5)
            self.avatar_label.pack(pady=(15, 5))
            self.avatar_preview.pack(pady=5)
            self.avatar_button.pack(padx=10, pady=5)
        else:
            self.menu_target = 45
            self.name_label.pack_forget()
            self.name_input.pack_forget()
            self.save_button.pack_forget()
            self.avatar_label.pack_forget()
            self.avatar_preview.pack_forget()
            self.avatar_button.pack_forget()
        self.animate_menu()

    def animate_menu(self):
        if self.menu_target > self.menu_width:
            step = 10
        else:
            step = -10
        self.menu_width += step
        if abs(self.menu_target - self.menu_width) < 10:
            self.menu_width = self.menu_target
        self.menu.configure(width=self.menu_width)
        self.grid_columnconfigure(0, minsize = self.menu_width)
        if self.menu_width != self.menu_target:
            self.after(10, self.animate_menu)
    def connect_to_server(self):
        try:
            self.sock = socket(
                AF_INET,
                SOCK_STREAM
            )

            self.sock.connect((HOST, PORT))
            self.connected = True

            self.add_system_message("Підключено до сервера!")

            # Запускаємо окремий потік для отримання повідомлень
            Thread(
                target=self.receive_loop,
                daemon=True
            ).start()

        except OSError as error:
            self.add_system_message(
                f"Не вдалося підключитися: {error}"
            )

    # Системні повідомлення
    def add_system_message(self, text):
        self.add_message("Система", text)

    # Безпечно надсилаємо дані серверу
    def send_data(self, data):
        if not self.connected or self.closing:
            return False

        try:
            with self.send_lock:
                self.sock.sendall(data)

            return True

        except OSError:
            self.connected = False
            return False


    # Коректно закриваємо з'єднання
    def on_closing(self):
        self.closing = True
        self.connected = False

        if self.sock:
            try:
                self.sock.shutdown(SHUT_RDWR)
                self.sock.close()
            except OSError:
                pass

        self.destroy()


    # Отримуємо повідомлення в окремому потоці
    def receive_loop(self):
        buffer = bytearray()

        while not self.closing:
            try:
                chunk = self.sock.recv(8192)

                if not chunk:
                    break

                buffer.extend(chunk)

                # Одним разом можуть прийти декілька повідомлень
                while b"\n" in buffer:
                    line, _, remainder = buffer.partition(b"\n")
                    buffer = bytearray(remainder)

                    if not line:
                        continue

                    try:
                        decoded = line.decode("utf-8")
                    except UnicodeDecodeError:
                        continue

                    # Оновлюємо вікно з головного потоку
                    self.after(
                        0,
                        self.process_message,
                        decoded
                    )

            except OSError:
                break

        self.connected = False

        if not self.closing:
            self.after(
                0,
                self.add_system_message,
                "З'єднання з сервером втрачено"
            )

    # =====================================
    # НАДСИЛАННЯ ЗОБРАЖЕНЬ
    # =====================================

    def open_and_send_image(self):
        if not self.connected:
            self.add_system_message("Немає підключення до сервера")
            return

        # Відкриваємо вікно вибору файлу
        path = filedialog.askopenfilename(
            filetypes=[
                ("Зображення", "*.png *.jpg *.jpeg *.gif *.webp")
            ]
        )

        if not path:
            return

        try:
            # Читаємо зображення у двійковому форматі
            with open(path, "rb") as file:
                raw = file.read()

            if len(raw) > MAX_IMAGE_SIZE:
                self.add_system_message(
                    "Зображення завелике. Максимум — 10 МБ"
                )
                return

            # Перетворюємо байти у Base64
            image_data = base64.b64encode(raw).decode("ascii")

            # Беремо лише назву файлу
            filename = os.path.basename(path).replace("@", "_")

            # Формуємо повідомлення для сервера
            message = (
                f"IMAGE@{self.username}@{filename}@{image_data}\n"
            )

            if not self.send_data(message.encode("utf-8")):
                self.add_system_message("Помилка надсилання зображення")
                return

            # Показуємо власне зображення в чаті
            pil_image = Image.open(io.BytesIO(raw))
            pil_image.thumbnail((320, 320))

            chat_image = CTkImage(
                light_image=pil_image,
                dark_image=pil_image,
                size=pil_image.size
            )

            self.add_message(
                self.username,
                image=chat_image
            )

        except Exception as error:
            self.add_system_message(
                f"Помилка: {error}"
            )




    # =====================================
    # Обробка повідомлень
    # =====================================

    def process_message(self, line):
        # Розділяємо повідомлення на частини
        parts = line.split("@", 3)

        message_type = parts[0]

        # Звичайне текстове повідомлення
        if message_type == "TEXT":
            if len(parts) < 3:
                return

            author = parts[1]
            text = parts[2]

            self.add_message(author, text)

        # Повідомлення із зображенням
        elif message_type == "IMAGE":
            if len(parts) < 4:
                return

            author = parts[1]
            filename = parts[2]
            image_data = parts[3]

            try:
                # Перетворюємо Base64 назад у звичайні байти
                raw = base64.b64decode(
                    image_data,
                    validate=True
                )

                # Відкриваємо зображення через Pillow
                pil_image = Image.open(
                    io.BytesIO(raw)
                )

                pil_image.load()

                # Змінюємо розмір для відображення в чаті
                pil_image.thumbnail((320, 320))

                # Перетворюємо зображення для CustomTkinter
                chat_image = CTkImage(
                    light_image=pil_image,
                    dark_image=pil_image,
                    size=pil_image.size
                )

                self.add_message(
                    author,
                    image=chat_image
                )

            except Exception as error:
                self.add_system_message(
                    f"Помилка відкриття зображення: {error}"
                )

        # Отримання оновлення аватарки
        elif message_type == "AVATAR_UPDATE":
            if len(parts) < 3:
                return

            author = parts[1]
            image_data = parts[2]

            try:
                # Декодуємо Base64
                raw = base64.b64decode(image_data, validate=True)

                # Відкриваємо зображення
                img = Image.open(io.BytesIO(raw)).convert("RGBA")

                # Перетворюємо його на кругле
                img = self.make_circular_avatar(img)

                # Створюємо CTkImage
                avatar = CTkImage(
                    light_image=img,
                    dark_image=img,
                    size=(40, 40)
                )

                # Зберігаємо аватарку користувача
                self.user_avatars[author] = avatar

            except Exception as error:
                print("Помилка отримання аватарки:", error)

        # =====================================
        # Обробка аватарок
        # =====================================

    def create_default_avatar(self):
        # Створюємо чорну круглу аватарку
        size = 128

        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        draw.ellipse(
            (0, 0, size - 1, size - 1),
            fill="black"
        )

        self.avatar_pil = img

        self.avatar_image = CTkImage(
            light_image=img,
            dark_image=img,
            size=(40, 40)
        )

    def make_circular_avatar(self, img, size=128):
        # Обрізаємо зображення по центру у формі квадрата
        width, height = img.size
        side = min(width, height)

        left = (width - side) // 2
        top = (height - side) // 2

        img = img.crop((
            left,
            top,
            left + side,
            top + side
        ))

        img = img.resize((size, size), Image.Resampling.LANCZOS)

        # Створюємо круглу маску
        mask = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(mask)

        draw.ellipse(
            (0, 0, size - 1, size - 1),
            fill=255
        )

        # Робимо кути прозорими
        output = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        output.paste(img, (0, 0), mask)

        return output

    def choose_avatar(self):
        # Відкриваємо вибір фотографії
        path = filedialog.askopenfilename(
            filetypes=[
                ("Зображення", "*.png *.jpg *.jpeg *.gif *.webp")
            ]
        )

        if not path:
            return

        try:
            # Відкриваємо фотографію
            img = Image.open(path).convert("RGBA")

            # Робимо її круглою
            img = self.make_circular_avatar(img)

            self.avatar_pil = img

            # Створюємо аватарку для CustomTkinter
            self.avatar_image = CTkImage(
                light_image=img,
                dark_image=img,
                size=(40, 40)
            )

            # Оновлюємо попередній перегляд
            self.avatar_preview.configure(
                image=self.avatar_image
            )

            # Надсилаємо аватарку серверу
            self.send_avatar_to_server()

        except Exception as error:
            self.add_system_message(
                f"Помилка завантаження аватарки: {error}"
            )

    def send_avatar_to_server(self):
        # Перетворюємо аватарку у Base64
        bio = io.BytesIO()

        self.avatar_pil.save(bio, format="PNG")

        b64 = base64.b64encode(
            bio.getvalue()
        ).decode("ascii")

        # Надсилаємо серверу
        message = f"AVATAR@{self.username}@{b64}\n"

        if not self.send_data(message.encode("utf-8")):
            self.add_system_message("Не вдалося надіслати аватарку")


window = MainWindow()
window.mainloop()
