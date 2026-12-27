"""Консоль команд для Minecraft Java Edition (Windows, Python 3)."""
import ctypes
import json
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path
from tkinter import messagebox, simpledialog

SAVE = Path.home() / "mc_console_commands.json"
DEFAULTS = {
    "Алмазный меч": "/give @s minecraft:diamond_sword",
    "64 алмаза": "/give @s minecraft:diamond 64",
    "День": "/time set day",
    "Ясная погода": "/weather clear",
    "Творческий режим": "/gamemode creative",
    "Выживание": "/gamemode survival",
    "Призвать свинью": "/summon minecraft:pig",
    "Вверх на 10 блоков": "/tp @s ~ ~10 ~",
    "Ночное зрение": "/effect give @s minecraft:night_vision 600",
    "Набор (2 команды)": "/give @s minecraft:torch 64 && /give @s minecraft:bread 16",
    "Все команды игры": "/help",
}

user32 = ctypes.WinDLL("user32", use_last_error=True)
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]


def send(scan, flags):
    item = INPUT(1, _UNION(ki=KEYBDINPUT(0, scan, flags, 0, 0)))
    user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))


def press(scan):
    send(scan, 0x0008)
    time.sleep(0.03)
    send(scan, 0x0008 | 0x0002)


def type_text(text):
    data = text.encode("utf-16-le")
    for i in range(0, len(data), 2):
        code = int.from_bytes(data[i:i + 2], "little")
        send(code, 0x0004)
        send(code, 0x0004 | 0x0002)
        time.sleep(0.005)


def find_game():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def check(hwnd, _):
        title, cls = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(64)
        user32.GetWindowTextW(hwnd, title, 256)
        user32.GetClassNameW(hwnd, cls, 64)
        if (user32.IsWindowVisible(hwnd) and "Minecraft" in title.value
                and cls.value in ("GLFW30", "LWJGL")):
            found.append(hwnd)
        return True

    user32.EnumWindows(check, 0)
    return found[0] if found else None


def run(commands):
    hwnd = find_game()
    if not hwnd:
        messagebox.showerror("Нет игры", "Сначала запустите Minecraft и зайдите в мир.")
        return
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.5)
    if user32.GetForegroundWindow() != hwnd:
        messagebox.showerror("Ошибка", "Не удалось переключиться на игру.")
        return
    if close_menu.get():
        press(0x01)  # Esc: закрыть меню паузы
        time.sleep(0.3)
    for command in commands.split("&&"):
        if user32.GetForegroundWindow() != hwnd:
            return
        press(0x14)  # T: открыть чат
        time.sleep(0.25)
        type_text(command.strip())
        time.sleep(0.1)
        press(0x1C)  # Enter
        time.sleep(0.3)


def save():
    SAVE.write_text(json.dumps(commands, ensure_ascii=False, indent=2), encoding="utf-8")


def refresh(*_):
    box.delete(0, tk.END)
    for name, cmd in commands.items():
        if search.get().lower() in (name + cmd).lower():
            box.insert(tk.END, name)


def selected():
    pick = box.curselection()
    return box.get(pick[0]) if pick else None


def on_select(_):
    name = selected()
    if name:
        entry.delete(0, tk.END)
        entry.insert(0, commands[name])


def add():
    cmd = entry.get().strip()
    if not cmd:
        return
    name = simpledialog.askstring("Сохранить", "Название команды:", initialvalue=selected() or "")
    if name:
        commands[name] = cmd
        save()
        refresh()


def delete():
    name = selected()
    if name:
        del commands[name]
        save()
        refresh()


try:
    commands = json.loads(SAVE.read_text(encoding="utf-8"))
except FileNotFoundError:
    commands = dict(DEFAULTS)
except (OSError, ValueError):
    SAVE.replace(SAVE.with_suffix(".bak"))
    commands = dict(DEFAULTS)

root = tk.Tk()
root.title("Консоль команд")
root.geometry("520x460")

search = tk.StringVar()
search.trace_add("write", refresh)
tk.Label(root, text="Поиск").pack(anchor="w", padx=8)
tk.Entry(root, textvariable=search).pack(fill="x", padx=8)
box = tk.Listbox(root, font=("Segoe UI", 11))
box.pack(fill="both", expand=True, padx=8, pady=6)
box.bind("<<ListboxSelect>>", on_select)
box.bind("<Double-Button-1>", lambda e: selected() and run(commands[selected()]))
entry = tk.Entry(root, font=("Consolas", 11))
entry.pack(fill="x", padx=8)
entry.bind("<Return>", lambda e: run(entry.get()))

row = tk.Frame(root)
row.pack(pady=6)
for label, action in (("Выполнить", lambda: run(entry.get())),
                      ("Сохранить", add), ("Удалить", delete)):
    tk.Button(row, text=label, command=action, width=14).pack(side="left", padx=4)

close_menu = tk.BooleanVar(value=True)
tk.Checkbutton(root, text="Нажимать Esc (если игра встаёт на паузу)",
               variable=close_menu).pack(pady=4)

refresh()
root.mainloop()
