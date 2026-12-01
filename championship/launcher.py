"""Desktop launcher. Frozen executable starts the existing CLI server in a child process."""
import os,sys,subprocess,threading,queue,webbrowser,tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path

def launch():
    root=tk.Tk();root.title('Typing Championship | v0.8R');root.geometry('760x540');root.minsize(560,430)
    frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='TYPING CHAMPIONSHIP',font=('Segoe UI',21,'bold')).pack(anchor='w')
    ttk.Label(frame,text='TYPE / ARENA • Local server').pack(anchor='w',pady=(0,14))
    lan=tk.BooleanVar(value=False)
    ttk.Checkbutton(frame,text='승인된 LAN 테스트 모드 (HTTP 평문)',variable=lan).pack(anchor='w')
    bar=ttk.Frame(frame);bar.pack(fill='x',pady=8)
    port=tk.StringVar(value='8080');admin_port=tk.StringVar(value='8081')
    ttk.Label(bar,text='참가 포트').pack(side='left');ttk.Entry(bar,textvariable=port,width=7).pack(side='left',padx=5)
    ttk.Label(bar,text='관리 포트').pack(side='left');ttk.Entry(bar,textvariable=admin_port,width=7).pack(side='left',padx=5)
    status=tk.StringVar(value='정지 상태');ttk.Label(frame,textvariable=status).pack(anchor='w')
    log=tk.Text(frame,height=13,wrap='word',font=('Consolas',10));log.pack(fill='both',expand=True,pady=8);log.configure(state='disabled')
    proc=None;messages=queue.Queue();links=[];admin_url=''
    def append(s):
        log.configure(state='normal');log.insert('end',s);log.see('end');log.configure(state='disabled')
    def start():
        nonlocal proc,admin_url,links
        if proc and proc.poll() is None:return
        try:
            p,a=int(port.get()),int(admin_port.get())
            if not (1024<=p<=65535 and 1024<=a<=65535 and p!=a):raise ValueError()
        except ValueError:
            messagebox.showerror('포트 오류','서로 다른 1024~65535 포트를 입력하세요.');return
        if lan.get() and not messagebox.askyesno('LAN 테스트','승인된 네트워크에서 가상 계정으로만 테스트하세요. HTTP는 암호화되지 않습니다. 시작할까요?'):return
        cmd=[sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve().parents[1]/'app.py')]
        cmd+=['--port',str(p),'--admin-port',str(a),'--no-browser']
        if lan.get():cmd.append('--lan')
        env=dict(os.environ,PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1',PYINSTALLER_RESET_ENVIRONMENT='1')
        try:proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError as exc:messagebox.showerror('실행 실패',str(exc));return
        child=proc;links=[];admin_url='';status.set('서버 시작 중…')
        log.configure(state='normal');log.delete('1.0','end');log.configure(state='disabled')
        start_btn.configure(state='disabled');stop_btn.configure(state='normal')
        def reader():
            for line in child.stdout:messages.put((child,line))
            child.wait();messages.put((child,None))
        threading.Thread(target=reader,daemon=True).start()
    def stop():
        if proc and proc.poll() is None and messagebox.askyesno('서버 종료','진행 중인 게임이 없는지 확인하세요. 종료할까요?'):
            proc.terminate();status.set('종료 중…')
    def copy():
        if not links:messagebox.showinfo('접속 주소','서버를 먼저 실행하세요.');return
        root.clipboard_clear();root.clipboard_append('\n'.join(links));status.set('참가자 주소 복사 완료')
    def admin():
        if admin_url:webbrowser.open(admin_url)
        else:messagebox.showinfo('관리자','서버를 먼저 실행하세요.')
    def poll():
        nonlocal links,admin_url
        while True:
            try:child,line=messages.get_nowait()
            except queue.Empty:break
            if child is not proc:continue
            if line is None:
                status.set('서버 종료 (코드 '+str(child.returncode)+')');start_btn.configure(state='normal');stop_btn.configure(state='disabled');links=[];admin_url='';continue
            append(line)
            if line.startswith('Participant:'):links=[x.strip() for x in line.split(': ',1)[1].split(',')]
            if line.startswith('Admin:'):
                admin_url=line.split(': ',1)[1].strip();status.set('접속 주소 확인 완료')
        root.after(120,poll)
    controls=ttk.Frame(frame);controls.pack(fill='x')
    start_btn=ttk.Button(controls,text='서버 시작',command=start);start_btn.pack(side='left',padx=(0,5))
    stop_btn=ttk.Button(controls,text='종료',command=stop,state='disabled');stop_btn.pack(side='left',padx=5)
    ttk.Button(controls,text='참가 주소 복사',command=copy).pack(side='left',padx=5)
    ttk.Button(controls,text='관리자 열기',command=admin).pack(side='left',padx=5)
    def close():
        if proc and proc.poll() is None:
            if not messagebox.askyesno('종료','서버가 종료됩니다. 닫을까요?'):return
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);poll();root.mainloop()
