from __future__ import annotations
import json, time, threading
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

try:
    import pyautogui
except Exception:
    pyautogui = None

APP_DIR = Path.home() / "ROBRunBot"
APP_DIR.mkdir(exist_ok=True)
CONFIG = APP_DIR / "config.json"

DEFAULTS = {
    "harvest_minutes": 30,
    "safe_item_x": None,
    "safe_item_y": None,
}

def load_config():
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        return {**DEFAULTS, **data}
    except Exception:
        return DEFAULTS.copy()

class RobRunBot(tk.Tk):
    BG = "#101411"
    PANEL = "#1a241d"
    GREEN = "#8be28e"
    FG = "#eef5ef"
    MUTED = "#a3b2a5"

    def __init__(self):
        super().__init__()
        self.title("ROB RUN BOT")
        self.geometry("920x690")
        self.minsize(820, 620)
        self.configure(bg=self.BG)
        self.cfg = load_config()
        self.timer_end = None
        self.timer_active = False
        self.capture_pending = False
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(200, self._tick)
        self.log("ROB RUN BOT запущен.")
        self.log("Это помощник управления вводом; игровой маршрут и распознавание столов ещё требуют калибровки.")

    def _build(self):
        head = tk.Frame(self, bg=self.BG)
        head.pack(fill="x", padx=26, pady=(20, 6))
        tk.Label(head, text="ROB RUN BOT", bg=self.BG, fg=self.FG,
                 font=("Segoe UI", 23, "bold")).pack(side="left")
        tk.Label(head, text="WINDOWS DESKTOP · MVP 0.4", bg=self.BG, fg=self.GREEN,
                 font=("Segoe UI", 9, "bold")).pack(side="right", pady=12)
        tk.Label(self, text="Внешний игровой помощник · мышь / клавиатура / таймер",
                 bg=self.BG, fg=self.MUTED, font=("Segoe UI", 10)).pack(anchor="w", padx=29, pady=(0, 15))

        status = tk.Frame(self, bg=self.PANEL, padx=18, pady=14)
        status.pack(fill="x", padx=26)
        tk.Label(status, text="СОСТОЯНИЕ", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.status_var = tk.StringVar(value="Готов к настройке")
        tk.Label(status, textvariable=self.status_var, bg=self.PANEL, fg=self.GREEN,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(5, 0))

        timer = tk.Frame(self, bg=self.PANEL, padx=18, pady=15)
        timer.pack(fill="x", padx=26, pady=12)
        tk.Label(timer, text="ТАЙМЕР СБОРА", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        line = tk.Frame(timer, bg=self.PANEL); line.pack(fill="x", pady=(10, 0))
        tk.Label(line, text="Интервал, минут", bg=self.PANEL, fg=self.FG,
                 font=("Segoe UI", 10)).pack(side="left")
        self.minutes_var = tk.StringVar(value=str(self.cfg["harvest_minutes"]))
        tk.Entry(line, textvariable=self.minutes_var, width=6, bg="#0d120e", fg=self.FG,
                 insertbackground=self.FG, relief="flat", font=("Segoe UI", 12)).pack(side="left", padx=10, ipady=5)
        self.clock_var = tk.StringVar(value="30:00")
        tk.Label(line, textvariable=self.clock_var, bg=self.PANEL, fg=self.GREEN,
                 font=("Segoe UI", 22, "bold")).pack(side="left", padx=18)
        tk.Button(line, text="ЗАПУСТИТЬ", command=self.start_timer, bg=self.GREEN,
                  fg="#102014", relief="flat", padx=16, pady=10,
                  font=("Segoe UI", 9, "bold")).pack(side="left", padx=6)
        tk.Button(line, text="СТОП", command=self.stop_timer, bg="#344238",
                  fg=self.FG, relief="flat", padx=16, pady=10,
                  font=("Segoe UI", 9, "bold")).pack(side="left", padx=6)

        safe = tk.Frame(self, bg=self.PANEL, padx=18, pady=15)
        safe.pack(fill="x", padx=26, pady=(0, 12))
        tk.Label(safe, text="БЫСТРОЕ ПЕРЕМЕЩЕНИЕ В СЕЙФ", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(safe, text="Ctrl + клик по слоту урожая в сумке",
                 bg=self.PANEL, fg=self.FG, font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(7, 3))
        self.coord_var = tk.StringVar(value=self._coord_label())
        tk.Label(safe, textvariable=self.coord_var, bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 10))
        row = tk.Frame(safe, bg=self.PANEL); row.pack(fill="x")
        tk.Button(row, text="ЗАПОМНИТЬ СЛОТ (5 СЕК.)", command=self.capture_slot,
                  bg=self.GREEN, fg="#102014", relief="flat", padx=13, pady=9,
                  font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Button(row, text="ТЕСТ CTRL + КЛИК", command=self.test_transfer,
                  bg="#344238", fg=self.FG, relief="flat", padx=13, pady=9,
                  font=("Segoe UI", 9, "bold")).pack(side="left", padx=8)
        tk.Button(row, text="СБРОСИТЬ КООРДИНАТУ", command=self.clear_slot,
                  bg="#344238", fg=self.FG, relief="flat", padx=13, pady=9,
                  font=("Segoe UI", 9, "bold")).pack(side="right")

        info = tk.Frame(self, bg=self.PANEL, padx=18, pady=13)
        info.pack(fill="x", padx=26, pady=(0, 12))
        tk.Label(info, text="ЧТО УЖЕ ЕСТЬ / ЧТО ЕЩЁ НУЖНО", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 7))
        tk.Label(info, text="✓ Таймер 30 минут  ·  ✓ Журнал  ·  ✓ Калибровка Ctrl+клика\n"
                 "○ Распознавание готовых растений  ·  ○ Обход столов  ·  ○ Автоперенос всех товаров",
                 bg=self.PANEL, fg=self.FG, justify="left", font=("Segoe UI", 9)).pack(anchor="w")

        logs = tk.Frame(self, bg=self.PANEL, padx=14, pady=10)
        logs.pack(fill="both", expand=True, padx=26, pady=(0, 20))
        tk.Label(logs, text="ЖУРНАЛ", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 6))
        self.log_box = tk.Text(logs, height=6, bg="#0b100c", fg="#d0dfd2",
                               relief="flat", font=("Consolas", 9), state="disabled")
        self.log_box.pack(fill="both", expand=True)

    def log(self, msg):
        if not hasattr(self, "log_box"): return
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _coord_label(self):
        x, y = self.cfg.get("safe_item_x"), self.cfg.get("safe_item_y")
        return "Слот не откалиброван." if x is None or y is None else f"Слот: X={x}, Y={y}"

    def save_config(self):
        try:
            self.cfg["harvest_minutes"] = int(self.minutes_var.get())
        except Exception:
            pass
        CONFIG.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    def capture_slot(self):
        if pyautogui is None:
            messagebox.showerror("Нет библиотеки", "Закрой приложение и запусти setup.bat.")
            return
        if self.capture_pending: return
        self.capture_pending = True
        self.log("Наведи курсор точно на слот урожая в сумке. Сохраняю координату через 5 секунд…")
        self.after(5000, self._finish_capture)

    def _finish_capture(self):
        if not self.capture_pending: return
        self.capture_pending = False
        x, y = pyautogui.position()
        self.cfg["safe_item_x"], self.cfg["safe_item_y"] = int(x), int(y)
        self.save_config()
        self.coord_var.set(self._coord_label())
        self.log(f"Координата слота сохранена: {x}, {y}.")

    def test_transfer(self):
        if pyautogui is None:
            messagebox.showerror("Нет библиотеки", "Закрой приложение и запусти setup.bat.")
            return
        x, y = self.cfg.get("safe_item_x"), self.cfg.get("safe_item_y")
        if x is None or y is None:
            messagebox.showwarning("Сначала настройка", "Нажми «Запомнить слот» и наведи курсор на предмет урожая.")
            return
        if not messagebox.askyesno("Проверка Ctrl+клика",
            "Открой в игре интерфейс сейфа и сумки. Убедись, что сохранённая координата попадает на нужный слот.\n\nВыполнить один Ctrl+клик?"):
            return
        try:
            pyautogui.moveTo(x, y, duration=0.15)
            pyautogui.keyDown("ctrl")
            pyautogui.click()
            pyautogui.keyUp("ctrl")
            self.log("Выполнен один Ctrl+клик. Проверь, переместился ли предмет.")
        except Exception as exc:
            try: pyautogui.keyUp("ctrl")
            except Exception: pass
            self.log(f"Ошибка управления мышью: {exc}")

    def clear_slot(self):
        self.cfg["safe_item_x"] = self.cfg["safe_item_y"] = None
        self.save_config()
        self.coord_var.set(self._coord_label())
        self.log("Координата слота очищена.")

    def start_timer(self):
        try:
            mins = int(self.minutes_var.get())
            if not 1 <= mins <= 240: raise ValueError
        except ValueError:
            messagebox.showerror("Интервал", "Введите целое число от 1 до 240.")
            return
        self.cfg["harvest_minutes"] = mins
        self.save_config()
        self.timer_end = time.monotonic() + mins * 60
        self.timer_active = True
        self.status_var.set("Ожидание созревания")
        self.log(f"Таймер запущен на {mins} минут.")

    def stop_timer(self):
        self.timer_active = False
        self.timer_end = None
        self.clock_var.set("—")
        self.status_var.set("Остановлено")
        self.log("Таймер остановлен.")

    def _tick(self):
        if self.timer_active and self.timer_end is not None:
            remain = max(0, int(self.timer_end - time.monotonic()))
            self.clock_var.set(f"{remain//60:02d}:{remain%60:02d}")
            if remain == 0:
                self.timer_active = False
                self.status_var.set("Пора собирать урожай")
                self.log("30-минутный цикл завершён. Автоматический обход столов ещё не подключён.")
                messagebox.showinfo("ROB RUN BOT", "Пора собирать урожай. Автоматический сбор пока не включён.")
        self.after(250, self._tick)

    def _close(self):
        self.timer_active = False
        self.destroy()

if __name__ == "__main__":
    RobRunBot().mainloop()
