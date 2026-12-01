"""V0.9 desktop server manager, modeled after the thank-you event launcher."""
import os,sys,subprocess,threading,queue,webbrowser,tkinter as tk,tempfile,time,json,urllib.request
from tkinter import ttk,messagebox
from pathlib import Path
from championship.network import addresses

def launch():
    root=tk.Tk();root.title('Typing Championship | Server Manager v0.9');root.geometry('780x680');root.minsize(650,570)
    root.configure(bg='#edf2f7')
    style=ttk.Style(root)
    style.configure('Header.TLabel',font=('Segoe UI',23,'bold'),foreground='#172b4d')
    style.configure('State.TLabel',font=('Segoe UI',11,'bold'),foreground='#175cd3')
    frame=ttk.Frame(root,padding=20);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='TYPING CHAMPIONSHIP',style='Header.TLabel').pack(anchor='w')
    ttk.Label(frame,text='Passion4Dream  ·  Server Control V0.9').pack(anchor='w',pady=(0,12))
    status=tk.StringVar(value='STOPPED · 서버 정지')
    ttk.Label(frame,textvariable=status,style='State.TLabel').pack(anchor='w',pady=(0,8))
    config=ttk.LabelFrame(frame,text='네트워크 및 서버 설정',padding=12);config.pack(fill='x')
    lan=tk.BooleanVar(value=False);ip=tk.StringVar(value='127.0.0.1');port=tk.StringVar(value='8080');admin_port=tk.StringVar(value='8081')
    shared=tk.StringVar(value='http://127.0.0.1:8080');admin_url=tk.StringVar(value='http://127.0.0.1:8081')
    key=tk.StringVar(value='서버 시작 후 표시')
    proc=None;messages=queue.Queue();stop_path=None;temp=None;closing=False;ready=False;checking=False;detecting=False
    def preview(*_):
        shared.set('http://'+(ip.get() if lan.get() else '127.0.0.1')+':'+port.get())
        admin_url.set('http://127.0.0.1:'+admin_port.get())
    def copy(value):
        root.clipboard_clear();root.clipboard_append(value.get())
    def detect():
        nonlocal detecting
        if detecting:return
        detecting=True;refresh.configure(state='disabled')
        def work():messages.put(('addresses',addresses()))
        threading.Thread(target=work,daemon=True).start()
    def enable_inputs(enabled):
        for item in (lan_box,port_entry,admin_entry,refresh):item.configure(state='normal' if enabled else 'disabled')
        ip_box.configure(state='readonly' if enabled else 'disabled')
        start_btn.configure(state='normal' if enabled else 'disabled')
        stop_btn.configure(state='disabled' if enabled else 'normal')
    def toggle():
        preview()
    lan_box=ttk.Checkbutton(config,text='승인된 내부 네트워크 접속 허용 (LAN · HTTP)',variable=lan,command=toggle);lan_box.grid(row=0,column=0,columnspan=4,sticky='w',pady=(0,6))
    ttk.Label(config,text='자동 탐지된 PC IP').grid(row=1,column=0,sticky='w')
    ip_box=ttk.Combobox(config,textvariable=ip,state='readonly',values=['127.0.0.1']);ip_box.grid(row=1,column=1,columnspan=2,sticky='ew',padx=8)
    refresh=ttk.Button(config,text='IP 다시 탐지',command=detect);refresh.grid(row=1,column=3,sticky='e')
    ttk.Label(config,text='참여자 포트').grid(row=2,column=0,sticky='w',pady=(8,0))
    port_entry=ttk.Entry(config,textvariable=port,width=9);port_entry.grid(row=2,column=1,sticky='w',padx=8,pady=(8,0))
    ttk.Label(config,text='관리자 포트').grid(row=2,column=2,sticky='w',pady=(8,0))
    admin_entry=ttk.Entry(config,textvariable=admin_port,width=9);admin_entry.grid(row=2,column=3,sticky='w',pady=(8,0))
    config.columnconfigure(1,weight=1)
    for v in (ip,port,admin_port):v.trace_add('write',preview)
    urls=ttk.LabelFrame(frame,text='접속 주소 · 실행 전 미리보기',padding=12);urls.pack(fill='x',pady=12);urls.columnconfigure(1,weight=1)
    def url_row(row,label,var,command):
        ttk.Label(urls,text=label).grid(row=row,column=0,sticky='w',pady=4)
        ttk.Entry(urls,textvariable=var,state='readonly').grid(row=row,column=1,sticky='ew',padx=8,pady=4)
        ttk.Button(urls,text='복사',command=lambda:copy(var)).grid(row=row,column=2,padx=3)
        ttk.Button(urls,text='열기',command=command).grid(row=row,column=3,padx=3)
    def open_url(var):
        if ready:webbrowser.open(var.get())
        else:messagebox.showinfo('접속 안내','서버를 먼저 시작하세요.')
    url_row(0,'참여자 공유 주소',shared,lambda:open_url(shared))
    url_row(1,'관리자 전용 주소',admin_url,lambda:open_url(admin_url))
    ttk.Label(urls,text='관리자 로그인 코드').grid(row=2,column=0,sticky='w')
    ttk.Entry(urls,textvariable=key,state='readonly').grid(row=2,column=1,sticky='ew',padx=8)
    ttk.Button(urls,text='복사',command=lambda:copy(key)).grid(row=2,column=2,padx=3)
    log=tk.Text(frame,height=8,wrap='word',font=('Consolas',9));log.pack(fill='both',expand=True,pady=(0,12));log.configure(state='disabled')
    def append(s):
        log.configure(state='normal');log.insert('end',s);log.see('end');log.configure(state='disabled')
    def start():
        nonlocal proc,stop_path,temp,ready,checking
        if proc and proc.poll() is None:return
        try:
            p,a=int(port.get()),int(admin_port.get())
            if not (1024<=p<=65535 and 1024<=a<=65535 and p!=a):raise ValueError()
        except ValueError:messagebox.showerror('포트 오류','서로 다른 1024~65535 포트를 입력하세요.');return
        if lan.get():
            if ip.get()=='127.0.0.1' or ip.get() not in list(ip_box['values']):
                messagebox.showerror('IP 오류','LAN에 사용할 실제 PC IP를 선택하세요.');return
            if not messagebox.askyesno('LAN 테스트','승인된 네트워크에서 가상 계정으로만 테스트하세요. HTTP는 암호화되지 않습니다. 시작할까요?'):return
        temp=tempfile.TemporaryDirectory(prefix='typing-stop-');stop_path=Path(temp.name)/'stop'
        cmd=[sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve().parents[1]/'app.py')]
        cmd+=['--port',str(p),'--admin-port',str(a),'--no-browser','--stop-file',str(stop_path)]
        if lan.get():cmd+=['--lan','--bind-ip',ip.get()]
        env=dict(os.environ,PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1',PYINSTALLER_RESET_ENVIRONMENT='1')
        try:proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError as exc:
            temp.cleanup();temp=None;messagebox.showerror('실행 실패',str(exc));return
        ready=False;checking=False;key.set('확인 중');status.set('STARTING · 서버 시작 중');enable_inputs(False);preview()
        log.configure(state='normal');log.delete('1.0','end');log.configure(state='disabled')
        child=proc
        def reader():
            for line in child.stdout:messages.put(('line',child,line))
            child.wait();messages.put(('exit',child,child.returncode))
        threading.Thread(target=reader,daemon=True).start()
    def verify():
        nonlocal checking
        if checking:return
        checking=True;child=proc;links=(shared.get(),admin_url.get())
        def worker():
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(40):
                if child.poll() is not None:return
                try:
                    for url,role in zip(links,('participant','admin')):
                        with opener.open(url+'/health',timeout=1) as response:
                            if json.load(response).get('role')!=role:raise ValueError('wrong server')
                    messages.put(('ready',child));return
                except Exception:time.sleep(.25)
            messages.put(('timeout',child))
        threading.Thread(target=worker,daemon=True).start()
    def stop(force=False):
        nonlocal ready
        if proc and proc.poll() is None:
            if not force and not messagebox.askyesno('서버 종료','진행 중인 게임이 없는지 확인하세요. 종료할까요?'):return
            ready=False;status.set('STOPPING · 정상 종료 중')
            if stop_path:stop_path.touch()
            stop_btn.configure(state='disabled')
    def close():
        nonlocal closing
        if proc and proc.poll() is None:
            if not messagebox.askyesno('종료','서버도 종료됩니다. 닫을까요?'):return
            closing=True;stop(True)
        else:root.destroy()
    controls=ttk.Frame(frame);controls.pack(fill='x')
    start_btn=tk.Button(controls,text='▶  서버 시작',command=start,bg='#16834b',fg='white',font=('Segoe UI',12,'bold'),relief='flat',pady=10);start_btn.pack(side='left',fill='x',expand=True,padx=(0,6))
    stop_btn=tk.Button(controls,text='■  서버 종료',command=stop,bg='#bc3333',fg='white',font=('Segoe UI',12,'bold'),relief='flat',pady=10,state='disabled');stop_btn.pack(side='left',fill='x',expand=True,padx=(6,0))
    def poll():
        nonlocal ready,checking,temp,detecting
        while True:
            try:msg=messages.get_nowait()
            except queue.Empty:break
            kind=msg[0]
            if kind=='addresses':
                detecting=False
                if proc and proc.poll() is None:continue
                vals=msg[1] or ['127.0.0.1'];ip_box['values']=vals
                if ip.get() not in vals:ip.set(vals[0])
                refresh.configure(state='normal');continue
            if msg[1] is not proc:continue
            if kind=='line':
                line=msg[2];append(line)
                if line.startswith('Admin code:'):
                    key.set(line.split(': ',1)[1].strip());verify()
            elif kind=='ready':
                if stop_path and stop_path.exists():continue
                ready=True;status.set('RUNNING · 접속 가능');webbrowser.open(admin_url.get())
            elif kind=='timeout':
                status.set('ERROR · 서버 응답 없음');append('서버 응답 확인 실패. 종료 후 로그를 확인하세요.\n')
            elif kind=='exit':
                ready=False;checking=False;status.set('STOPPED · 종료 코드 '+str(msg[2]));key.set('서버 시작 후 표시');enable_inputs(True)
                if temp:temp.cleanup();temp=None
                if closing:root.destroy();return
        root.after(100,poll)
    root.protocol('WM_DELETE_WINDOW',close);preview();detect();poll();root.mainloop()
