"""Консоль команд для Minecraft Java Edition (Windows, Python 3)."""
import ctypes
import json
import random
import re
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

VERSIONS = ["1.21.5 и новее", "1.20.5 - 1.21.4", "1.13 - 1.20.4", "1.8 - 1.12"]


def make_cheats(v):
    old = v == VERSIONS[3]

    def gear(item, ench, count=1):
        if v in VERSIONS[:2]:
            body = ",".join(f"{n}:{lvl}" for n, _, lvl in ench)
            if v == VERSIONS[1]:
                body = "levels:{" + body + "}"
            return f"/give @p netherite_{item}[enchantments={{{body}}},unbreakable={{}}]"
        if not old:
            body = ",".join(f"{{id:{n},lvl:{lvl}}}" for n, _, lvl in ench)
            return f"/give @p diamond_{item}{{Enchantments:[{body}],Unbreakable:1}}"
        body = ",".join(f"{{id:{i},lvl:{lvl}}}" for _, i, lvl in ench)
        return f"/give @p diamond_{item} 1 0 {{ench:[{body}]}}"

    def effect(name, level):
        head = f"/effect @p {name}" if old else f"/effect give @p {name}"
        return f"{head} 999999 {level} true"

    prot = [("protection", 0, 255), ("thorns", 7, 255)]
    apple = "/give @p golden_apple 64 1" if old else "/give @p enchanted_golden_apple 64"
    result = {
        "Меч бога": gear("sword", [("sharpness", 16, 255), ("fire_aspect", 20, 255)]),
        "Броня бога": " && ".join(gear(p, prot) for p in ("helmet", "chestplate", "leggings", "boots")),
        "Кирка бога": gear("pickaxe", [("efficiency", 32, 255), ("fortune", 35, 255)]),
        "Топор бога": gear("axe", [("sharpness", 16, 255), ("efficiency", 32, 255)]),
        "Зачарованные яблоки": apple,
        "Неуязвимость": effect("resistance", 4) + " && " + effect("regeneration", 4),
        "Суперсила и скорость": effect("strength", 50) + " && " + effect("speed", 5),
        "Быстрое копание": effect("haste", 10),
        "1000 уровней опыта": "/xp 1000L @p" if old else "/xp add @p 1000 levels",
    }
    return result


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


kernel32 = ctypes.WinDLL("kernel32")
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
target = None


def process_name(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return ""
    buf, size = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
    kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
    kernel32.CloseHandle(handle)
    return buf.value.rsplit("\\", 1)[-1].lower()


def find_game():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def check(hwnd, _):
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, 256)
        if (user32.IsWindowVisible(hwnd) and title.value
                and process_name(hwnd) in ("java.exe", "javaw.exe")):
            found.append((hwnd, title.value))
        return True

    user32.EnumWindows(check, 0)
    found.sort(key=lambda w: "Minecraft" not in w[1])
    return found[0] if found else None


def inject():
    global target
    game = find_game()
    if not game:
        target = None
        status.set("Игра не найдена")
        messagebox.showerror("Inject", "Не вижу окно Java. Запустите Minecraft Java. "
                             "Если игра запущена от администратора, запустите так же и консоль.")
        return
    target, title = game
    status.set("Подключено: " + title)
    match = re.search(r"1\.(\d+)(?:\.(\d+))?", title)
    if match:
        minor, patch = int(match[1]), int(match[2] or 0)
        if (minor, patch) >= (21, 5):
            version.set(VERSIONS[0])
        elif (minor, patch) >= (20, 5):
            version.set(VERSIONS[1])
        elif minor >= 13:
            version.set(VERSIONS[2])
        else:
            version.set(VERSIONS[3])
    elif re.search(r"\b2\d\.\d", title):
        version.set(VERSIONS[0])


def run(commands):
    if "<ник>" in commands:
        nick = simpledialog.askstring("Игрок", "Ник игрока:")
        if not nick or not nick.strip():
            return
        commands = commands.replace("<ник>", nick.strip())
    if not target or not user32.IsWindow(target):
        inject()
    hwnd = target
    if not hwnd:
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
        history.insert(0, f"{time.strftime('%H:%M:%S')}  {command.strip()}")
        history.delete(50, tk.END)
        time.sleep(0.3)


def save():
    SAVE.write_text(json.dumps(commands, ensure_ascii=False, indent=2), encoding="utf-8")


def server_commands():
    old = version.get() == VERSIONS[3]
    modes = ("0", "1", "3") if old else ("survival", "creative", "spectator")
    result = {f"ГМ-{n}": f"/gamemode {m}" for n, m in zip((0, 1, 3), modes)}
    result.update({
        "Выдать OP": "/op <ник>", "Забрать OP": "/deop <ник>",
        "Бан": "/ban <ник>", "Разбан": "/pardon <ник>", "Кик": "/kick <ник>",
        "Телепорт к игроку": "/tp <ник>",
        "Добавить в белый список": "/whitelist add <ник>",
        "Список игроков": "/list",
        "Spawn (плагин)": "/spawn", "Home (плагин)": "/home",
        "Sethome (плагин)": "/sethome", "Back (плагин)": "/back",
        "Fly (плагин)": "/fly", "Heal (плагин)": "/heal",
        "Feed (плагин)": "/feed", "God (плагин)": "/god",
        "TPA (плагин)": "/tpa <ник>", "Mute (плагин)": "/mute <ник>",
    })
    return result


def all_commands():
    return {**commands, **server_commands(), **make_cheats(version.get())}


def refresh(*_):
    box.delete(0, tk.END)
    for name, cmd in all_commands().items():
        if search.get().lower() in (name + cmd).lower():
            box.insert(tk.END, name)


def selected():
    pick = box.curselection()
    return box.get(pick[0]) if pick else None


def on_select(_):
    name = selected()
    if name:
        entry.delete(0, tk.END)
        entry.insert(0, all_commands()[name])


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
    if name in commands:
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
root.geometry("880x680")
root.resizable(False, False)
root.tk_setPalette(background="#000000", foreground="#00ff66",
                   activeBackground="#063d1c", activeForeground="#00ff66",
                   selectBackground="#00ff66", selectForeground="#000000",
                   insertBackground="#00ff66", highlightBackground="#000000")

canvas = tk.Canvas(root, bg="#000000", highlightthickness=0)
canvas.pack(fill="both", expand=True)
panel = tk.Frame(canvas, highlightthickness=1, highlightbackground="#00ff66")
canvas.create_window(440, 340, window=panel, width=520, height=660)

WORDS = ["> injecting...", "0x4F3A9C", "access granted", "scan: java.exe",
         "loading modules", "01101001", "bypass[ok]", "root@mc:~#", "decrypt 87%"]
columns = [(x, [canvas.create_text(x, 15 + i * 20, anchor="w", fill="#0a8f3c",
                                   font=("Consolas", 10)) for i in range(34)])
           for x in (8, 712)]
typing = [["", random.choice(WORDS)] for _ in columns]


def animate():
    for state, (_, lines) in zip(typing, columns):
        typed, goal = state
        if len(typed) < len(goal):
            state[0] = goal[:len(typed) + 1]
            canvas.itemconfig(lines[-1], text=state[0] + "_")
        else:
            for upper, lower in zip(lines, lines[1:]):
                canvas.itemconfig(upper, text=canvas.itemcget(lower, "text").rstrip("_"))
            canvas.itemconfig(lines[-1], text="")
            state[:] = ["", random.choice(WORDS)]
    root.after(60, animate)


status = tk.StringVar(value="Не подключено")
version = tk.StringVar(value=VERSIONS[0])
top = tk.Frame(panel)
top.pack(fill="x", padx=8, pady=6)
tk.Button(top, text="Inject", command=inject, width=10).pack(side="left")
tk.OptionMenu(top, version, *VERSIONS, command=refresh).pack(side="right")
tk.Label(panel, textvariable=status).pack(anchor="w", padx=8)
version.trace_add("write", lambda *a: root.after_idle(refresh))

search = tk.StringVar()
search.trace_add("write", refresh)
tk.Label(panel, text="Поиск").pack(anchor="w", padx=8)
tk.Entry(panel, textvariable=search).pack(fill="x", padx=8)
box = tk.Listbox(panel, font=("Segoe UI", 11))
box.pack(fill="both", expand=True, padx=8, pady=6)
box.bind("<<ListboxSelect>>", on_select)
box.bind("<Double-Button-1>", lambda e: selected() and run(all_commands()[selected()]))
entry = tk.Entry(panel, font=("Consolas", 11))
entry.pack(fill="x", padx=8)
entry.bind("<Return>", lambda e: run(entry.get()))

row = tk.Frame(panel)
row.pack(pady=6)
for label, action in (("Выполнить", lambda: run(entry.get())),
                      ("Сохранить", add), ("Удалить", delete)):
    tk.Button(row, text=label, command=action, width=14).pack(side="left", padx=4)

close_menu = tk.BooleanVar(value=True)
tk.Checkbutton(panel, text="Нажимать Esc (если игра встаёт на паузу)",
               variable=close_menu).pack(pady=4)

tk.Label(panel, text="Только что введено (двойной щелчок - повтор)").pack(anchor="w", padx=8)
history = tk.Listbox(panel, height=6, font=("Consolas", 9))
history.pack(fill="x", padx=8, pady=(0, 8))
history.bind("<Double-Button-1>", lambda e: history.curselection()
             and run(history.get(history.curselection()[0]).split("  ", 1)[1]))

refresh()
animate()
root.mainloop()
