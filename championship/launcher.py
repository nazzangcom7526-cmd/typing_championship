"""TYPE / ARENA V0.8 desktop control panel (Tk, standard library)."""
import os
import queue
import sys
import threading
import webbrowser
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from .runtime import Runtime
from .backup import snapshot, restore


def run_launcher(create_app):
    root = tk.Tk()
    root.title("TYPE / ARENA  |  V0.8 Server Control")
    root.geometry("790x690")
    root.minsize(720, 660)
    root.configure(bg="#101b24")
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        # Hide only an exclusively owned console, never a shared terminal.
        try:
            import ctypes
            kernel = ctypes.windll.kernel32
            pids = (ctypes.c_ulong * 8)()
            if kernel.GetConsoleProcessList(pids, 8) == 1:
                ctypes.windll.user32.ShowWindow(kernel.GetConsoleWindow(), 0)
        except Exception:
            pass

    folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "TypingChampionship"
    db = folder / "championship.sqlite3"
    runtime = Runtime(create_app, folder)
    jobs = queue.Queue()
    busy = False
    closing = False
    last_state = None
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TButton", padding=(12, 8), font=("Malgun Gothic", 10))
    style.configure("Start.TButton", background="#c9f75d", foreground="#132217",
                    font=("Malgun Gothic", 11, "bold"))
    style.map("Start.TButton", background=[("active", "#b6e34e")])
    style.configure("TCheckbutton", background="#1c2b36", foreground="#e5eef1")
    style.map("TCheckbutton", background=[("active", "#1c2b36")])
    style.configure("TEntry", padding=6)
    style.configure("TCombobox", padding=6)

    def label(parent, text="", size=11, color="#e5eef1", bg="#1c2b36", bold=False, **kw):
        return tk.Label(parent, text=text, font=("Malgun Gothic", size, "bold" if bold else "normal"),
                        fg=color, bg=bg, anchor="w", **kw)

    def section(title):
        frame = tk.Frame(root, bg="#1c2b36", padx=18, pady=12)
        frame.pack(fill="x", padx=24, pady=(0, 10))
        label(frame, title, 12, "#c9f75d", bold=True).pack(fill="x", pady=(0, 8))
        return frame

    header = tk.Frame(root, bg="#101b24", padx=24, pady=15)
    header.pack(fill="x")
    label(header, "TYPE / ARENA", 24, "#c9f75d", "#101b24", True).pack(fill="x")
    label(header, "TOURNAMENT SERVER  /  V0.8 PROTOTYPE", 10, "#a2b5bf", "#101b24").pack(fill="x")

    mode = section("01  서버 운영")
    status = tk.StringVar(value="●  서버 정지")
    label(mode, textvariable=status, size=13, bold=True).pack(fill="x", pady=(0, 7))
    settings = tk.Frame(mode, bg="#1c2b36")
    settings.pack(fill="x")
    port = tk.StringVar(value="8080")
    admin_port = tk.StringVar(value="8081")
    lan = tk.BooleanVar(value=False)
    label(settings, "참가 포트").pack(side="left")
    port_entry = ttk.Entry(settings, textvariable=port, width=7)
    port_entry.pack(side="left", padx=(6, 16))
    label(settings, "관리 포트").pack(side="left")
    admin_entry = ttk.Entry(settings, textvariable=admin_port, width=7)
    admin_entry.pack(side="left", padx=(6, 16))
    lan_check = ttk.Checkbutton(settings, text="승인된 LAN 시험", variable=lan)
    lan_check.pack(side="left")
    controls = tk.Frame(mode, bg="#1c2b36")
    controls.pack(fill="x", pady=(10, 0))

    def start():
        try:
            p, a = int(port.get()), int(admin_port.get())
            if not (1024 <= p <= 65535 and 1024 <= a <= 65535 and p != a):
                raise ValueError("서로 다른 1024~65535 포트를 입력하세요.")
            if lan.get() and not messagebox.askyesno(
                "LAN 시험", "HTTP는 암호화되지 않습니다. 승인된 네트워크에서 가상 데이터로만 시험하세요. 계속할까요?", parent=root):
                return
            runtime.start(p, a, lan.get())
            refresh()
        except Exception as exc:
            messagebox.showerror("시작 오류", str(exc), parent=root)

    def stop():
        if messagebox.askyesno("서버 종료", "진행 중인 참가자의 접속이 끊어집니다. 서버를 종료할까요?", parent=root):
            runtime.stop()
            refresh()

    start_btn = ttk.Button(controls, text="▶ 서버 시작", style="Start.TButton", command=start)
    start_btn.pack(side="left", padx=(0, 8))
    stop_btn = ttk.Button(controls, text="■ 서버 종료", command=stop)
    stop_btn.pack(side="left")
    label(controls, "기본: 내 PC에서만 접속", color="#a2b5bf", size=9).pack(side="right")

    conn = section("02  접속 주소 및 관리자 코드")
    addresses = tk.StringVar()
    code = tk.StringVar()
    def copy(value):
        if value:
            root.clipboard_clear()
            root.clipboard_append(value)
    row = tk.Frame(conn, bg="#1c2b36")
    row.pack(fill="x", pady=(0, 8))
    label(row, "참가 주소", width=10).pack(side="left")
    combo = ttk.Combobox(row, textvariable=addresses, state="readonly")
    combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
    url_copy = ttk.Button(row, text="주소 복사", command=lambda: copy(addresses.get()))
    url_copy.pack(side="left", padx=(0, 6))
    player_open = ttk.Button(row, text="참가 화면", command=lambda: webbrowser.open(addresses.get()))
    player_open.pack(side="left")
    row = tk.Frame(conn, bg="#1c2b36")
    row.pack(fill="x")
    label(row, "관리 코드", width=10).pack(side="left")
    ttk.Entry(row, textvariable=code, state="readonly").pack(side="left", fill="x", expand=True, padx=(0, 8))
    code_copy = ttk.Button(row, text="코드 복사", command=lambda: copy(code.get()))
    code_copy.pack(side="left", padx=(0, 6))
    admin_open = ttk.Button(row, text="관리자 열기", command=lambda: webbrowser.open(runtime.admin_url))
    admin_open.pack(side="left")

    data = section("03  데이터 보호")
    label(data, str(folder), 9, "#a2b5bf", wraplength=650).pack(fill="x", pady=(0, 6))
    bar = tk.Frame(data, bg="#1c2b36")
    bar.pack(fill="x")

    def launch_job(operation):
        nonlocal busy
        if busy or not runtime.idle():
            return
        busy = True
        def work():
            try:
                jobs.put((True, operation()))
            except Exception as exc:
                jobs.put((False, str(exc)))
        threading.Thread(target=work, daemon=True).start()
        refresh()

    def backup_click():
        if not db.is_file():
            messagebox.showinfo("백업", "먼저 서버를 시작해 데이터베이스를 생성하세요.", parent=root)
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = filedialog.asksaveasfilename(parent=root, defaultextension=".sqlite3",
                    initialfile=f"TYPE_ARENA_{stamp}.sqlite3", filetypes=[("SQLite backup", "*.sqlite3")])
        if target:
            launch_job(lambda: f"백업 완료\n{snapshot(db, target)}")

    def restore_click():
        source = filedialog.askopenfilename(parent=root, filetypes=[("SQLite backup", "*.sqlite3"), ("All files", "*.*")])
        if not source:
            return
        if not messagebox.askyesno("복원 확인", "다른 버전의 서버도 모두 종료했나요?\n현재 기록은 교체되며 복원 전 자동 백업됩니다.\n계속할까요?", parent=root):
            return
        launch_job(lambda: f"복원 완료\n복원 전 백업: {restore(source, db) or '기존 DB 없음'}")

    backup_btn = ttk.Button(bar, text="DB 백업", command=backup_click)
    backup_btn.pack(side="left", padx=(0, 8))
    restore_btn = ttk.Button(bar, text="DB 복원", command=restore_click)
    restore_btn.pack(side="left", padx=(0, 8))
    def open_folder():
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        else:
            webbrowser.open(folder.as_uri())
    ttk.Button(bar, text="데이터 폴더", command=open_folder).pack(side="left")
    label(data, "서버를 종료한 뒤 백업·복원하세요. 백업에는 회원 정보와 암호 해시가 포함됩니다.",
          9, "#a2b5bf", wraplength=650).pack(fill="x", pady=(6, 0))
    label(root, "개발용 프로토타입  ·  실제 사내 운영 전 보안 및 부하 검증 필요",
          9, "#a2b5bf", "#101b24", wraplength=700).pack(fill="x", padx=24, pady=4)

    def enabled(widget, yes):
        widget.configure(state="normal" if yes else "disabled")

    def refresh():
        nonlocal last_state, busy
        state = runtime.state
        idle = runtime.idle() and not busy and not closing
        ready = state == "running" and not closing
        labels = {"starting": "●  서버 시작 중", "running": "●  서버 실행 중",
                  "stopping": "●  서버 종료 중", "stopped": "●  서버 정지", "error": "●  실행 오류"}
        status.set("●  데이터 작업 중" if busy else labels[state])
        for widget in (start_btn, port_entry, admin_entry, lan_check, backup_btn, restore_btn):
            enabled(widget, idle)
        enabled(stop_btn, state in ("starting", "running") and not closing)
        for widget in (url_copy, player_open, code_copy, admin_open):
            enabled(widget, ready)
        combo.configure(state="readonly" if ready else "disabled")
        if state != last_state:
            combo.configure(values=runtime.urls if ready else [])
            addresses.set(runtime.urls[0] if ready else "")
            if ready and lan.get() and len(runtime.urls) > 1:
                addresses.set(runtime.urls[1])
            code.set(runtime.admin_code if ready else "")
            last_state = state
            if state == "error":
                messagebox.showerror("서버 오류", runtime.error, parent=root)

    def tick():
        nonlocal busy
        try:
            ok, msg = jobs.get_nowait()
            busy = False
            (messagebox.showinfo if ok else messagebox.showerror)("데이터 작업", msg, parent=root)
        except queue.Empty:
            pass
        if closing and runtime.idle() and not busy:
            root.destroy()
            return
        refresh()
        root.after(200, tick)

    def close():
        nonlocal closing
        if busy:
            messagebox.showinfo("데이터 작업", "현재 데이터 작업을 완료한 뒤 종료하세요.", parent=root)
            return
        if not runtime.idle() and not messagebox.askyesno("종료", "서버를 종료하고 프로그램을 닫을까요?", parent=root):
            return
        closing = True
        runtime.stop()

    root.protocol("WM_DELETE_WINDOW", close)
    tick()
    root.mainloop()
