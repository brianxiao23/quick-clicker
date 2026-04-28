import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from pynput import keyboard, mouse


APP_TITLE = "Quick Clicker"
DEFAULT_INTERVAL_MS = 100
DEFAULT_HOTKEY = "F6"
MIN_INTERVAL_MS = 1
MAX_INTERVAL_MS = 60_000

HOTKEYS = {
    "F6": keyboard.Key.f6,
    "F7": keyboard.Key.f7,
    "F8": keyboard.Key.f8,
    "F9": keyboard.Key.f9,
    "F10": keyboard.Key.f10,
    "F11": keyboard.Key.f11,
    "F12": keyboard.Key.f12,
}

BUTTONS = {
    "Left": mouse.Button.left,
    "Right": mouse.Button.right,
    "Middle": mouse.Button.middle,
}


class ClickerEngine:
    def __init__(self, status_queue):
        self.status_queue = status_queue
        self.mouse_controller = mouse.Controller()
        self.stop_event = threading.Event()
        self.thread = None
        self.lock = threading.Lock()
        self.interval_ms = DEFAULT_INTERVAL_MS
        self.button = mouse.Button.left

    def is_running(self):
        with self.lock:
            return self.thread is not None and self.thread.is_alive()

    def configure(self, interval_ms, button):
        with self.lock:
            self.interval_ms = interval_ms
            self.button = button

    def start(self, interval_ms, button):
        with self.lock:
            if self.thread is not None and self.thread.is_alive():
                return False

            self.interval_ms = interval_ms
            self.button = button
            self.stop_event.clear()
            self.thread = threading.Thread(target=self._click_loop, daemon=True)
            self.thread.start()
            return True

    def stop(self):
        with self.lock:
            if self.thread is None or not self.thread.is_alive():
                return False
            self.stop_event.set()
            return True

    def _snapshot_config(self):
        with self.lock:
            return self.interval_ms, self.button

    def _click_loop(self):
        self.status_queue.put(("running", True))
        try:
            while not self.stop_event.is_set():
                interval_ms, button = self._snapshot_config()
                self.mouse_controller.click(button)
                wait_seconds = max(interval_ms, MIN_INTERVAL_MS) / 1000
                self.stop_event.wait(wait_seconds)
        finally:
            self.status_queue.put(("running", False))


class QuickClickerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.minsize(430, 300)

        self.status_queue = queue.Queue()
        self.engine = ClickerEngine(self.status_queue)
        self.hotkey_listener = None
        self.hotkey_lock = threading.Lock()
        self.active_hotkey = HOTKEYS[DEFAULT_HOTKEY]
        self.hotkey_down = False
        self.closed = False

        self.interval_var = tk.StringVar(value=str(DEFAULT_INTERVAL_MS))
        self.hotkey_var = tk.StringVar(value=DEFAULT_HOTKEY)
        self.button_var = tk.StringVar(value="Left")
        self.status_var = tk.StringVar(value="Stopped")
        self.hint_var = tk.StringVar(value=self._hotkey_hint())

        self._build_ui()
        self._bind_events()
        self._start_hotkey_listener()
        self._poll_status_queue()

    def _build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main = ttk.Frame(self.root, padding=18)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(1, weight=1)

        title = ttk.Label(main, text=APP_TITLE, font=("Segoe UI", 18, "bold"))
        title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))

        ttk.Label(main, text="Interval (ms)").grid(row=1, column=0, sticky="w", pady=7)
        interval_entry = ttk.Entry(main, textvariable=self.interval_var, width=12)
        interval_entry.grid(row=1, column=1, sticky="ew", pady=7)

        ttk.Label(main, text="Mouse button").grid(row=2, column=0, sticky="w", pady=7)
        button_box = ttk.Combobox(
            main,
            textvariable=self.button_var,
            values=list(BUTTONS.keys()),
            state="readonly",
            width=12,
        )
        button_box.grid(row=2, column=1, sticky="ew", pady=7)

        ttk.Label(main, text="Toggle hotkey").grid(row=3, column=0, sticky="w", pady=7)
        hotkey_box = ttk.Combobox(
            main,
            textvariable=self.hotkey_var,
            values=list(HOTKEYS.keys()),
            state="readonly",
            width=12,
        )
        hotkey_box.grid(row=3, column=1, sticky="ew", pady=7)

        status_row = ttk.Frame(main)
        status_row.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(15, 8))
        status_row.columnconfigure(1, weight=1)

        ttk.Label(status_row, text="Status").grid(row=0, column=0, sticky="w")
        self.status_label = ttk.Label(
            status_row,
            textvariable=self.status_var,
            font=("Segoe UI", 11, "bold"),
        )
        self.status_label.grid(row=0, column=1, sticky="e")

        controls = ttk.Frame(main)
        controls.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8, 8))
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=1)

        self.start_button = ttk.Button(controls, text="Start", command=self.start_clicking)
        self.start_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.stop_button = ttk.Button(controls, text="Stop", command=self.stop_clicking)
        self.stop_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        ttk.Label(main, textvariable=self.hint_var, foreground="#555").grid(
            row=6,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(12, 0),
        )

    def _bind_events(self):
        self.hotkey_var.trace_add("write", self._on_hotkey_changed)
        self.interval_var.trace_add("write", self._on_config_changed)
        self.button_var.trace_add("write", self._on_config_changed)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _start_hotkey_listener(self):
        self.hotkey_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        self.hotkey_listener.start()

    def _on_key_press(self, key):
        should_toggle = False
        with self.hotkey_lock:
            if key == self.active_hotkey and not self.hotkey_down:
                self.hotkey_down = True
                should_toggle = True

        if should_toggle and not self.closed:
            self.status_queue.put(("toggle", None))

    def _on_key_release(self, key):
        with self.hotkey_lock:
            if key == self.active_hotkey:
                self.hotkey_down = False

    def _on_hotkey_changed(self, *_):
        with self.hotkey_lock:
            self.active_hotkey = HOTKEYS.get(self.hotkey_var.get(), HOTKEYS[DEFAULT_HOTKEY])
            self.hotkey_down = False
        self.hint_var.set(self._hotkey_hint())

    def _on_config_changed(self, *_):
        if not self.engine.is_running():
            return

        parsed = self._read_config(show_error=False)
        if parsed is None:
            return

        interval_ms, button = parsed
        self.engine.configure(interval_ms, button)

    def _read_config(self, show_error=True):
        raw_interval = self.interval_var.get().strip()
        try:
            interval_ms = int(raw_interval)
        except ValueError:
            if show_error:
                messagebox.showerror(APP_TITLE, "Interval must be a whole number.")
            return None

        if interval_ms < MIN_INTERVAL_MS or interval_ms > MAX_INTERVAL_MS:
            if show_error:
                messagebox.showerror(
                    APP_TITLE,
                    f"Interval must be between {MIN_INTERVAL_MS} and {MAX_INTERVAL_MS} ms.",
                )
            return None

        button = BUTTONS.get(self.button_var.get(), mouse.Button.left)
        return interval_ms, button

    def _hotkey_hint(self):
        return f"Press {self.hotkey_var.get()} to start or stop clicking."

    def toggle_clicking(self):
        if self.engine.is_running():
            self.stop_clicking()
        else:
            self.start_clicking()

    def start_clicking(self):
        parsed = self._read_config()
        if parsed is None:
            return

        interval_ms, button = parsed
        started = self.engine.start(interval_ms, button)
        if started:
            self._set_running_state(True)

    def stop_clicking(self):
        stopped = self.engine.stop()
        if stopped:
            self._set_running_state(False)

    def _set_running_state(self, running):
        if running:
            self.status_var.set("Running")
            self.start_button.state(["disabled"])
            self.stop_button.state(["!disabled"])
        else:
            self.status_var.set("Stopped")
            self.start_button.state(["!disabled"])
            self.stop_button.state(["disabled"])

    def _poll_status_queue(self):
        while True:
            try:
                event, payload = self.status_queue.get_nowait()
            except queue.Empty:
                break
            if event == "running":
                self._set_running_state(payload)
            elif event == "toggle":
                self.toggle_clicking()

        self.root.after(100, self._poll_status_queue)

    def close(self):
        self.closed = True
        self.engine.stop()
        if self.hotkey_listener is not None:
            self.hotkey_listener.stop()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = QuickClickerApp(root)
    app._set_running_state(False)
    root.mainloop()


if __name__ == "__main__":
    main()
