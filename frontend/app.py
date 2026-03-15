import customtkinter as ctk
import keyboard
import threading
import requests
import json
import time

API_URL = "http://127.0.0.1:8080/query"

COLORS = {
    "bg":            "#0b1120",
    "card":          "#111a2e",
    "input_bg":      "#162036",
    "hover":         "#1a2844",
    "active":        "#1e3050",
    "accent":        "#3b82f6",
    "accent_dim":    "#2563eb",
    "text":          "#e2e8f0",
    "text_sec":      "#94a3b8",
    "text_muted":    "#4b5a74",
    "border":        "#1e293b",
    "border_focus":  "#3b82f6",
    "red":           "#ef4444",
    "green":         "#22c55e",
    "separator":     "#1a2540",
}

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class QuickAction(ctk.CTkFrame):
    """A single clickable suggestion row with icon, label, and arrow."""

    def __init__(self, master, icon, label, command=None, **kwargs):
        super().__init__(master, **kwargs)
        self._cmd = command
        self.configure(
            fg_color=COLORS["card"],
            corner_radius=10,
            height=50,
            cursor="hand2",
        )
        self.grid_columnconfigure(1, weight=1)

        self._icon_frame = ctk.CTkFrame(
            self, width=34, height=34,
            fg_color=COLORS["input_bg"], corner_radius=8,
        )
        self._icon_frame.grid(row=0, column=0, padx=(12, 8), pady=10)
        self._icon_frame.grid_propagate(False)

        self._icon = ctk.CTkLabel(
            self._icon_frame, text=icon,
            font=("Segoe UI Emoji", 15),
            text_color=COLORS["accent"],
        )
        self._icon.place(relx=0.5, rely=0.5, anchor="center")

        self._label = ctk.CTkLabel(
            self, text=label,
            font=("Segoe UI", 14),
            text_color=COLORS["text"],
            anchor="w",
        )
        self._label.grid(row=0, column=1, padx=(0, 8), pady=10, sticky="w")

        self._arrow = ctk.CTkLabel(
            self, text="›",
            font=("Segoe UI", 20),
            text_color=COLORS["text_muted"], width=20,
        )
        self._arrow.grid(row=0, column=2, padx=(0, 14), pady=10)

        for w in (self, self._icon_frame, self._icon, self._label, self._arrow):
            w.bind("<Enter>", self._enter)
            w.bind("<Leave>", self._leave)
            w.bind("<Button-1>", self._click)

    def _enter(self, _):
        self.configure(fg_color=COLORS["hover"])
        self._icon_frame.configure(fg_color=COLORS["active"])
        self._arrow.configure(text_color=COLORS["accent"])

    def _leave(self, _):
        self.configure(fg_color=COLORS["card"])
        self._icon_frame.configure(fg_color=COLORS["input_bg"])
        self._arrow.configure(text_color=COLORS["text_muted"])

    def _click(self, _):
        if self._cmd:
            self._cmd()


class StatusDot(ctk.CTkFrame):
    """Tiny colored dot used as a connection status indicator."""

    def __init__(self, master, **kwargs):
        super().__init__(master, width=8, height=8, corner_radius=4, **kwargs)
        self.configure(fg_color=COLORS["text_muted"])
        self.grid_propagate(False)

    def set_status(self, ok: bool):
        self.configure(fg_color=COLORS["green"] if ok else COLORS["red"])


class NexisApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Nexis")
        self.geometry("540x440")
        self.configure(fg_color=COLORS["bg"])
        self.attributes("-topmost", True)
        self.overrideredirect(True)

        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - 270
        y = (self.winfo_screenheight() // 2) - 220
        self.geometry(f"540x440+{x}+{y}")

        self.withdraw()
        self.is_visible = False
        self._results_mode = False

        self._build_ui()
        self._setup_hotkey()
        self._setup_drag()
        self._check_backend()

    # ── UI ───────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self._build_titlebar()      # row 0
        self._build_separator(1)    # row 1
        self._build_search(2)       # row 2
        self._build_body(3)         # row 3

    def _build_titlebar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent", height=42)
        bar.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 0))
        bar.grid_columnconfigure(2, weight=1)

        logo = ctk.CTkLabel(
            bar, text="◆",
            font=("Segoe UI Symbol", 20),
            text_color=COLORS["accent"], width=22,
        )
        logo.grid(row=0, column=0, padx=(0, 7))

        title = ctk.CTkLabel(
            bar, text="Nexis",
            font=("Segoe UI Semibold", 17),
            text_color=COLORS["text"],
        )
        title.grid(row=0, column=1, padx=(0, 0))

        subtitle = ctk.CTkLabel(
            bar, text="Command Palette",
            font=("Segoe UI", 13),
            text_color=COLORS["text_muted"],
        )
        subtitle.grid(row=0, column=2, sticky="w", padx=(8, 0))

        ctrl = ctk.CTkFrame(bar, fg_color="transparent")
        ctrl.grid(row=0, column=3)

        self._status_dot = StatusDot(ctrl)
        self._status_dot.grid(row=0, column=0, padx=(0, 10), pady=1)

        self._menu_btn = ctk.CTkButton(
            ctrl, text="☰", width=30, height=30,
            fg_color="transparent", hover_color=COLORS["hover"],
            text_color=COLORS["text_muted"], font=("Segoe UI", 14),
            corner_radius=6, command=self._toggle_suggestions,
        )
        self._menu_btn.grid(row=0, column=1, padx=2)

        self._close_btn = ctk.CTkButton(
            ctrl, text="✕", width=30, height=30,
            fg_color="transparent", hover_color=COLORS["red"],
            text_color=COLORS["text_muted"], font=("Segoe UI", 13),
            corner_radius=6, command=self.hide_window,
        )
        self._close_btn.grid(row=0, column=2, padx=(2, 0))

        self._bar = bar

    def _build_separator(self, row):
        sep = ctk.CTkFrame(self, fg_color=COLORS["separator"], height=1)
        sep.grid(row=row, column=0, sticky="ew", padx=18, pady=(12, 0))

    def _build_search(self, row):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", padx=18, pady=(14, 0))
        frame.grid_columnconfigure(0, weight=1)

        self._search_box = ctk.CTkFrame(
            frame, fg_color=COLORS["input_bg"],
            corner_radius=12, border_width=1,
            border_color=COLORS["border"],
        )
        self._search_box.grid(row=0, column=0, sticky="ew")
        self._search_box.grid_columnconfigure(1, weight=1)

        mag = ctk.CTkLabel(
            self._search_box, text="🔍",
            font=("Segoe UI Emoji", 14), width=18,
            text_color=COLORS["text_muted"],
        )
        mag.grid(row=0, column=0, padx=(14, 6), pady=12)

        self.input_entry = ctk.CTkEntry(
            self._search_box,
            placeholder_text="Ask Nexis anything…",
            font=("Segoe UI", 15), height=44,
            fg_color="transparent", border_width=0,
            text_color=COLORS["text"],
            placeholder_text_color=COLORS["text_muted"],
        )
        self.input_entry.grid(row=0, column=1, sticky="ew", padx=(0, 14), pady=2)
        self.input_entry.bind("<Return>", self._handle_query)
        self.input_entry.bind("<Escape>", lambda _: self.hide_window())
        self.input_entry.bind("<FocusIn>", lambda _: self._search_box.configure(border_color=COLORS["border_focus"]))
        self.input_entry.bind("<FocusOut>", lambda _: self._search_box.configure(border_color=COLORS["border"]))

        self._shortcut_label = ctk.CTkLabel(
            frame, text="Ctrl + Space to toggle",
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted"],
        )
        self._shortcut_label.grid(row=1, column=0, sticky="e", pady=(4, 0), padx=4)

    def _build_body(self, row):
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=row, column=0, sticky="nsew", padx=18, pady=(10, 18))
        self.body.grid_columnconfigure(0, weight=1)
        self._show_suggestions()

    # ── Suggestions / Results views ──────────────────────────────────

    def _clear_body(self):
        for w in self.body.winfo_children():
            w.destroy()

    def _show_suggestions(self):
        self._clear_body()
        self._results_mode = False
        self.body.grid_rowconfigure(10, weight=0)

        header = ctk.CTkLabel(
            self.body, text="Quick Actions",
            font=("Segoe UI Semibold", 12),
            text_color=COLORS["text_muted"], anchor="w",
        )
        header.grid(row=0, column=0, sticky="w", pady=(2, 8), padx=2)

        suggestions = [
            ("🔎", "Find startup notes"),
            ("🧠", "Should I start a company?"),
            ("📊", "Show system insights"),
        ]
        for i, (icon, label) in enumerate(suggestions):
            action = QuickAction(
                self.body, icon=icon, label=label,
                command=lambda q=label: self._run_query(q),
            )
            action.grid(row=i + 1, column=0, sticky="ew", pady=(0, 6))

    def _show_results_view(self):
        self._clear_body()
        self._results_mode = True

        top = ctk.CTkFrame(self.body, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        top.grid_columnconfigure(1, weight=1)

        back = ctk.CTkButton(
            top, text="←  Back", width=70, height=28,
            fg_color=COLORS["input_bg"], hover_color=COLORS["hover"],
            text_color=COLORS["text_sec"], font=("Segoe UI", 12),
            corner_radius=8, command=self._show_suggestions,
        )
        back.grid(row=0, column=0)

        self._mode_tag = ctk.CTkLabel(
            top, text="", font=("Segoe UI", 11),
            text_color=COLORS["accent"], anchor="e",
        )
        self._mode_tag.grid(row=0, column=1, sticky="e")

        self.body.grid_rowconfigure(1, weight=1)

        self.output_textbox = ctk.CTkTextbox(
            self.body,
            font=("Cascadia Code", 13),
            fg_color=COLORS["card"],
            text_color=COLORS["text"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
            wrap="word",
            activate_scrollbars=True,
        )
        self.output_textbox.grid(row=1, column=0, sticky="nsew")
        self.output_textbox.configure(state="disabled")

    def _toggle_suggestions(self):
        if self._results_mode:
            self._show_suggestions()
        else:
            self.input_entry.focus()

    # ── Query handling ───────────────────────────────────────────────

    def _run_query(self, query):
        self.input_entry.delete(0, "end")
        self.input_entry.insert(0, query)
        self._handle_query()

    def _handle_query(self, _=None):
        query = self.input_entry.get().strip()
        if not query:
            return

        if not self._results_mode:
            self._show_results_view()

        self._mode_tag.configure(text="")
        self._set_output("⏳  Thinking…")
        threading.Thread(target=self._api_call, args=(query,), daemon=True).start()

    def _api_call(self, query):
        try:
            t0 = time.time()
            resp = requests.post(API_URL, json={"question": query}, timeout=600)
            resp.raise_for_status()
            data = resp.json()
            elapsed = time.time() - t0

            mode = data.get("mode", "UNKNOWN")
            self._mode_tag.configure(text=f"{mode}  ·  {elapsed:.1f}s")

            if mode == "FILE_SEARCH":
                results = data.get("results", [])
                if not results:
                    body = "No matching files found."
                else:
                    parts = []
                    for i, r in enumerate(results[:5]):
                        parts.append(
                            f"  {i+1}. {r.get('filename')}\n"
                            f"     {r.get('path')}\n"
                            f"     {r.get('snippet', '')}"
                        )
                    body = "\n\n".join(parts)
            else:
                body = data.get("final_answer", json.dumps(data, indent=2))
                if mode == "DECISION":
                    conf = data.get("confidence_score")
                    body += f"\n\n✦ Confidence: {conf}"

            self._set_output(body)

        except requests.exceptions.ConnectionError:
            self._set_output(
                "⚠  Could not connect to the backend.\n"
                "   Make sure uvicorn is running on port 8080."
            )
        except Exception as e:
            self._set_output(f"⚠  Error: {e}")

    def _set_output(self, text):
        if not self._results_mode:
            return
        self.output_textbox.configure(state="normal")
        self.output_textbox.delete("1.0", "end")
        self.output_textbox.insert("1.0", text)
        self.output_textbox.configure(state="disabled")

    # ── Backend health check ─────────────────────────────────────────

    def _check_backend(self):
        def ping():
            try:
                r = requests.get("http://127.0.0.1:8080/", timeout=3)
                ok = r.status_code == 200
            except Exception:
                ok = False
            self._status_dot.set_status(ok)
        threading.Thread(target=ping, daemon=True).start()
        self.after(15000, self._check_backend)

    # ── Window chrome ────────────────────────────────────────────────

    def _setup_hotkey(self):
        def listen():
            keyboard.add_hotkey("ctrl+space", self.toggle_window)
            keyboard.wait()
        threading.Thread(target=listen, daemon=True).start()

    def _setup_drag(self):
        self._dx = 0
        self._dy = 0

        def start(e):
            self._dx, self._dy = e.x, e.y

        def drag(e):
            self.geometry(f"+{self.winfo_x() + e.x - self._dx}+{self.winfo_y() + e.y - self._dy}")

        for w in (self._bar,):
            w.bind("<Button-1>", start)
            w.bind("<B1-Motion>", drag)
        for child in self._bar.winfo_children():
            if not isinstance(child, ctk.CTkButton):
                child.bind("<Button-1>", start)
                child.bind("<B1-Motion>", drag)

    def toggle_window(self):
        if self.is_visible:
            self.hide_window()
        else:
            self.show_window()

    def show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()
        self.input_entry.focus()
        self.is_visible = True
        self._check_backend()

    def hide_window(self):
        self.withdraw()
        self.is_visible = False
        self.input_entry.delete(0, "end")
        if self._results_mode:
            self._show_suggestions()


if __name__ == "__main__":
    app = NexisApp()
    app.mainloop()
