# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk,messagebox
import socket,json,sys

TOKEN=None
USER=None
def send(command,**fields):
    if TOKEN: fields.setdefault("Token",TOKEN)
    with socket.create_connection(('127.0.0.1',5050),timeout=5) as s:
        s.sendall((json.dumps(dict(Command=command,**fields),ensure_ascii=False)+'\n').encode()); r=json.loads(s.makefile('rb').readline())
    if not r['Ok']: raise ValueError(r['Message'])
    return r
class App:
    def __init__(self,root):
        self.root=root;self.role=USER["Role"];root.title('\u0413\u0443\u0440\u0442\u043e\u0436\u0438\u0442\u043e\u043a \u2014 \u0430\u0434\u043c\u0456\u043d\u0456\u0441\u0442\u0440\u0443\u0432\u0430\u043d\u043d\u044f');root.title(root.title()+' | Student management v2');root.geometry('1060x590');root.minsize(760,450);root.configure(bg='#f1f5f8')
        style=ttk.Style();style.theme_use('clam');style.configure('TButton',padding=8);style.configure('Treeview',rowheight=32,font=('DejaVu Sans',11));style.configure('Treeview.Heading',font=('DejaVu Sans',11,'bold'));style.configure('TNotebook.Tab',padding=(12,8))
        frame=tk.Frame(root,bg='#f1f5f8',padx=22,pady=18);frame.pack(fill='both',expand=True)
        tk.Label(frame,text=('\u0410\u0434\u043c\u0456\u043d\u0456\u0441\u0442\u0440\u0443\u0432\u0430\u043d\u043d\u044f \u0433\u0443\u0440\u0442\u043e\u0436\u0438\u0442\u043a\u0443' if self.role=='admin' else '\u041a\u0430\u0431\u0456\u043d\u0435\u0442 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430'),font=('DejaVu Sans',22,'bold'),bg='#f1f5f8',fg='#16374b').pack(anchor='w')
        self.stats=tk.StringVar();tk.Label(frame,textvariable=self.stats,bg='#f1f5f8',fg='#426075',font=('DejaVu Sans',11)).pack(anchor='w',pady=8)
        bar=tk.Frame(frame,bg='#f1f5f8');bar.pack(fill='x',pady=(0,12))
        for title,cmd in [('\u041e\u043d\u043e\u0432\u0438\u0442\u0438',self.refresh),('\u0414\u043e\u0434\u0430\u0442\u0438 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430',self.student_dialog),('\u041f\u043e\u0441\u0435\u043b\u0438\u0442\u0438',self.in_dialog),('\u0412\u0438\u0441\u0435\u043b\u0438\u0442\u0438',self.checkout)]:
            if self.role != "admin" and cmd != self.refresh: continue
            tk.Button(bar,text=title,command=lambda c=cmd:self.safe(c),bg='#285c78',fg='white',activebackground='#16374b',activeforeground='white',relief='flat',padx=14,pady=8).pack(side='left',padx=(0,8))
        room_bar=tk.Frame(frame,bg='#f1f5f8');room_bar.pack(fill='x',pady=(0,10))
        for title,cmd in [('\u0414\u043e\u0434\u0430\u0442\u0438 \u043a\u0456\u043c\u043d\u0430\u0442\u0443',self.add_room),('\u0420\u0435\u0434\u0430\u0433\u0443\u0432\u0430\u0442\u0438 \u043a\u0456\u043c\u043d\u0430\u0442\u0443',self.edit_room),('\u0412\u0438\u0434\u0430\u043b\u0438\u0442\u0438 \u043a\u0456\u043c\u043d\u0430\u0442\u0443',self.delete_room)]:
            if self.role != "admin": continue
            ttk.Button(room_bar,text=title,command=lambda c=cmd:self.safe(c)).pack(side='left',padx=(0,8))
        self.tabs=ttk.Notebook(frame);self.tabs.pack(fill='both',expand=True);self.trees={}
        for key,title,cols in [('ROOMS','\u041a\u0456\u043c\u043d\u0430\u0442\u0438',[('Number','\u041d\u043e\u043c\u0435\u0440'),('Capacity','\u041c\u0456\u0441\u0442\u043a\u0456\u0441\u0442\u044c'),('Occupied','\u0417\u0430\u0439\u043d\u044f\u0442\u043e'),('Free','\u0412\u0456\u043b\u044c\u043d\u043e')]),('STUDENTS','\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0438',[('FullName','\u041f\u0406\u0411'),('GroupName','\u0413\u0440\u0443\u043f\u0430'),('Card','\u041a\u0432\u0438\u0442\u043e\u043a'),('Login','\u041b\u043e\u0433\u0456\u043d'),('AccountStatus','\u0410\u043a\u0430\u0443\u043d\u0442')]),('SETTLEMENTS','\u041f\u043e\u0441\u0435\u043b\u0435\u043d\u043d\u044f \u0442\u0430 \u0456\u0441\u0442\u043e\u0440\u0456\u044f',[('FullName','\u0421\u0442\u0443\u0434\u0435\u043d\u0442'),('RoomNumber','\u041a\u0456\u043c\u043d\u0430\u0442\u0430'),('CheckIn','\u041f\u043e\u0441\u0435\u043b\u0435\u043d\u043d\u044f'),('CheckOut','\u0412\u0438\u0441\u0435\u043b\u0435\u043d\u043d\u044f')])]:
            if self.role != "admin" and key=="STUDENTS": continue
            if self.role != "admin" and key=="SETTLEMENTS": key="MY_SETTLEMENTS"
            tab=ttk.Frame(self.tabs);self.tabs.add(tab,text=title);tree=ttk.Treeview(tab,columns=[k for k,v in cols],show='headings',selectmode='browse');tree.pack(fill='both',expand=True);self.trees[key]=tree
            for k,v in cols:tree.heading(k,text=v);tree.column(k,width=170)
            if key=='STUDENTS':
                controls=ttk.Frame(tab,padding=(0,5)); controls.pack(fill='x',side='top',before=tree)
                for title,fn in [('\u0420\u0435\u0434\u0430\u0433\u0443\u0432\u0430\u0442\u0438 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430',self.edit_student),('\u0412\u0438\u0434\u0430\u043b\u0438\u0442\u0438 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430',self.delete_student),('\u0417\u0430\u0431\u043b\u043e\u043a\u0443\u0432\u0430\u0442\u0438',lambda:self.block_student(True)),('\u0420\u043e\u0437\u0431\u043b\u043e\u043a\u0443\u0432\u0430\u0442\u0438',lambda:self.block_student(False))]:
                    ttk.Button(controls,text=title,command=lambda f=fn:self.safe(f)).pack(side='left',padx=(0,5))

        tab=ttk.Frame(self.tabs);self.tabs.add(tab,text='\u0417\u0430\u044f\u0432\u043a\u0438');cols=[('FullName','\u0421\u0442\u0443\u0434\u0435\u043d\u0442'),('RoomNumber','\u041a\u0456\u043c\u043d\u0430\u0442\u0430'),('Status','\u0421\u0442\u0430\u0442\u0443\u0441'),('CreatedAt','\u0414\u0430\u0442\u0430 \u043f\u043e\u0434\u0430\u043d\u043d\u044f')]
        tree=ttk.Treeview(tab,columns=[k for k,v in cols],show='headings',selectmode='browse');tree.pack(fill='both',expand=True);self.trees['APPLICATIONS']=tree
        for k,v in cols: tree.heading(k,text=v);tree.column(k,width=170)
        if self.role=='admin':
            ttk.Button(room_bar,text='\u041f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u0442\u0438 \u0437\u0430\u044f\u0432\u043a\u0443',command=lambda:self.safe(lambda:self.decide('APPROVE'))).pack(side='left')
            ttk.Button(room_bar,text='\u0412\u0456\u0434\u0445\u0438\u043b\u0438\u0442\u0438 \u0437\u0430\u044f\u0432\u043a\u0443',command=lambda:self.safe(lambda:self.decide('REJECT'))).pack(side='left')
        else: ttk.Button(room_bar,text='\u041f\u043e\u0434\u0430\u0442\u0438 \u0437\u0430\u044f\u0432\u043a\u0443',command=lambda:self.safe(self.apply)).pack(side='left')
        ttk.Button(bar,text='\u0412\u0438\u0439\u0442\u0438',command=self.logout).pack(side='right')
        ttk.Label(bar,text=USER['Login']+' / '+USER['Role']).pack(side='right',padx=10)
        self.status=tk.StringVar(value='\u0413\u043e\u0442\u043e\u0432\u043e');tk.Label(frame,textvariable=self.status,bg='#f1f5f8').pack(anchor='w',pady=(10,0));self.safe(self.refresh); self.timer=self.root.after(3000,self.auto_refresh)
    def auto_refresh(self):
        try:
            if not self.root.grab_current(): self.refresh()
        except Exception as e:
            self.status.set(str(e))
            if isinstance(e,ValueError) and str(e) in ('\u041f\u043e\u0442\u0440\u0456\u0431\u043d\u043e \u0443\u0432\u0456\u0439\u0442\u0438 \u0432 \u0441\u0438\u0441\u0442\u0435\u043c\u0443.','\u041e\u0431\u043b\u0456\u043a\u043e\u0432\u0438\u0439 \u0437\u0430\u043f\u0438\u0441 \u0437\u0430\u0431\u043b\u043e\u043a\u043e\u0432\u0430\u043d\u043e.'):
                messagebox.showwarning('\u0421\u0435\u0441\u0456\u044e \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u043e','\u0421\u0435\u0441\u0456\u044e \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u043e. \u0423\u0432\u0456\u0439\u0434\u0456\u0442\u044c \u0437\u043d\u043e\u0432\u0443.',parent=self.root)
                self.logout(); return
        self.timer=self.root.after(3000,self.auto_refresh)
    def logout(self):
        global TOKEN,USER
        try: send("LOGOUT")
        except Exception: pass
        self.root.after_cancel(self.timer); TOKEN=None; USER=None
        for child in self.root.winfo_children(): child.destroy()
        Login(self.root)
    def apply(self):
        rooms=[r for r in self.data["ROOMS"] if r["Free"]>0]
        def action(w):
            if w[0].current()<0: raise ValueError("\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u043a\u0456\u043c\u043d\u0430\u0442\u0443.")
            return send("APPLY",RoomId=rooms[w[0].current()]["Id"])
        return self.dialog("\u0417\u0430\u044f\u0432\u043a\u0430 \u043d\u0430 \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u043d\u044f",[("\u041a\u0456\u043c\u043d\u0430\u0442\u0430",[r["Number"] for r in rooms])],action)
    def decide(self,command):
        self.tabs.select(len(self.trees)-1); sel=self.trees["APPLICATIONS"].selection()
        if not sel: raise ValueError("\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u0437\u0430\u044f\u0432\u043a\u0443 \u0432 \u0442\u0430\u0431\u043b\u0438\u0446\u0456.")
        r=send(command,ApplicationId=int(sel[0])); self.refresh(); self.status.set(r["Message"])
    def safe(self,fn):
        try:fn()
        except Exception as e:self.status.set(str(e));messagebox.showerror('\u041f\u043e\u043c\u0438\u043b\u043a\u0430',str(e),parent=self.root)
    def refresh(self):
        self.data={k:send(k)['Data'] for k in self.trees}
        for k,tree in self.trees.items():
            selected=tree.selection()
            tree.delete(*tree.get_children())
            for r in self.data[k]:
                labels={'pending':'\u041d\u0430 \u0440\u043e\u0437\u0433\u043b\u044f\u0434\u0456','approved':'\u041f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d\u043e','rejected':'\u0412\u0456\u0434\u0445\u0438\u043b\u0435\u043d\u043e','none':'\u0411\u0435\u0437 \u0430\u043a\u0430\u0443\u043d\u0442\u0430','blocked':'\u0417\u0430\u0431\u043b\u043e\u043a\u043e\u0432\u0430\u043d\u043e','enabled':'\u0410\u043a\u0442\u0438\u0432\u043d\u0438\u0439'}
                values=[labels.get(r[c],r[c]) if c in ('Status','AccountStatus') else (r[c] if r[c] is not None else ('\u2014' if c=='Login' else '\u0410\u043a\u0442\u0438\u0432\u043d\u0435')) for c in tree['columns']]
                tree.insert('','end',iid=str(r['Id']),values=values)
            if selected and tree.exists(selected[0]): tree.selection_set(selected[0])
        self.stats.set(f"\u041a\u0456\u043c\u043d\u0430\u0442: {len(self.data['ROOMS'])}   |   \u0412\u0456\u043b\u044c\u043d\u0438\u0445 \u043c\u0456\u0441\u0446\u044c: {sum(r['Free'] for r in self.data['ROOMS'])}   |   \u0417\u0430\u044f\u0432\u043e\u043a: {len(self.data['APPLICATIONS'])}");self.status.set('\u041f\u0456\u0434\u043a\u043b\u044e\u0447\u0435\u043d\u043e \u0434\u043e \u0441\u0435\u0440\u0432\u0435\u0440\u0430. \u0414\u0430\u043d\u0456 \u043e\u043d\u043e\u0432\u043b\u0435\u043d\u043e.')
    def dialog(self,title,fields,action):
        d=tk.Toplevel(self.root);d.title(title);d.geometry('440x315+310+145');d.transient(self.root);d.grab_set();f=ttk.Frame(d,padding=20);f.pack(fill='both',expand=True);widgets=[]
        for label,options in fields:
            ttk.Label(f,text=label).pack(anchor='w');w=ttk.Combobox(f,values=options,state='readonly') if options is not None else ttk.Entry(f);w.pack(fill='x',pady=(3,10));widgets.append(w)
        def save():
            try:
                result=action(widgets);d.destroy();self.refresh();self.status.set(result['Message'])
            except Exception as e:messagebox.showerror('\u041f\u043e\u043c\u0438\u043b\u043a\u0430',str(e),parent=d)
        ttk.Button(f,text='\u0417\u0431\u0435\u0440\u0435\u0433\u0442\u0438',command=save).pack(side='left');ttk.Button(f,text='\u0421\u043a\u0430\u0441\u0443\u0432\u0430\u0442\u0438',command=d.destroy).pack(side='left',padx=8)
        return d,widgets,save
    def selected_room(self):
        self.tabs.select(0);selected=self.trees['ROOMS'].selection()
        if not selected: raise ValueError('\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u043a\u0456\u043c\u043d\u0430\u0442\u0443 \u0443 \u0442\u0430\u0431\u043b\u0438\u0446\u0456.')
        return next(r for r in self.data['ROOMS'] if str(r['Id'])==selected[0])
    def room_dialog(self,room=None):
        self.tabs.select(0)
        def action(w):
            try: capacity=int(w[1].get())
            except ValueError: raise ValueError('\u041c\u0456\u0441\u0442\u043a\u0456\u0441\u0442\u044c \u043c\u0430\u0454 \u0431\u0443\u0442\u0438 \u0434\u043e\u0434\u0430\u0442\u043d\u0438\u043c \u0446\u0456\u043b\u0438\u043c \u0447\u0438\u0441\u043b\u043e\u043c.')
            return send('UPDATE_ROOM' if room else 'ADD_ROOM',RoomId=room['Id'] if room else 0,Number=w[0].get(),Capacity=capacity)
        d,w,save=self.dialog('\u0420\u0435\u0434\u0430\u0433\u0443\u0432\u0430\u0442\u0438 \u043a\u0456\u043c\u043d\u0430\u0442\u0443' if room else '\u0414\u043e\u0434\u0430\u0442\u0438 \u043a\u0456\u043c\u043d\u0430\u0442\u0443',[('\u041d\u043e\u043c\u0435\u0440 \u043a\u0456\u043c\u043d\u0430\u0442\u0438',None),('\u041a\u0456\u043b\u044c\u043a\u0456\u0441\u0442\u044c \u043c\u0456\u0441\u0446\u044c',None)],action)
        if room:
            w[0].insert(0,room['Number']);w[1].insert(0,str(room['Capacity']))
        w[0].focus_set()
        return d,w,save
    def add_room(self): return self.room_dialog()
    def edit_room(self): return self.room_dialog(self.selected_room())
    def delete_room(self):
        room=self.selected_room()
        if room['Occupied']: raise ValueError('\u0421\u043f\u043e\u0447\u0430\u0442\u043a\u0443 \u0432\u0438\u0441\u0435\u043b\u0456\u0442\u044c \u0443\u0441\u0456\u0445 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0456\u0432 \u0437 \u043a\u0456\u043c\u043d\u0430\u0442\u0438.')
        if messagebox.askyesno('\u041f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d\u043d\u044f',f"\u0412\u0438\u0434\u0430\u043b\u0438\u0442\u0438 \u043a\u0456\u043c\u043d\u0430\u0442\u0443 {room['Number']}? \u0406\u0441\u0442\u043e\u0440\u0456\u044e \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u044c \u0431\u0443\u0434\u0435 \u0437\u0431\u0435\u0440\u0435\u0436\u0435\u043d\u043e.",parent=self.root):
            r=send('DELETE_ROOM',RoomId=room['Id']);self.refresh();self.status.set(r['Message'])
    def student_dialog(self):return self.dialog('\u0414\u043e\u0434\u0430\u0442\u0438 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430',[('\u041f\u0406\u0411',None),('\u0413\u0440\u0443\u043f\u0430',None),('\u041d\u043e\u043c\u0435\u0440 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0441\u044c\u043a\u043e\u0433\u043e \u043a\u0432\u0438\u0442\u043a\u0430',None)],lambda w:send('ADD_STUDENT',FullName=w[0].get(),GroupName=w[1].get(),Card=w[2].get()))
    def selected_student(self):
        self.tabs.select(1); sel=self.trees['STUDENTS'].selection()
        if not sel: raise ValueError('\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0443 \u0442\u0430\u0431\u043b\u0438\u0446\u0456.')
        return next(r for r in self.data['STUDENTS'] if str(r['Id'])==sel[0])
    def edit_student(self):
        student=self.selected_student()
        def action(w):
            return send('UPDATE_STUDENT',StudentId=student['Id'],FullName=w[0].get(),GroupName=w[1].get(),Card=w[2].get())
        d,w,save=self.dialog('\u0420\u0435\u0434\u0430\u0433\u0443\u0432\u0430\u0442\u0438 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430',[('\u041f\u0406\u0411',None),('\u0413\u0440\u0443\u043f\u0430',None),('\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0441\u044c\u043a\u0438\u0439 \u043a\u0432\u0438\u0442\u043e\u043a',None)],action)
        for widget,key in zip(w,('FullName','GroupName','Card')): widget.insert(0,student[key])
        return d,w,save
    def delete_student(self):
        student=self.selected_student()
        if messagebox.askyesno('\u041f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d\u043d\u044f',f"\u0412\u0438\u0434\u0430\u043b\u0438\u0442\u0438 {student['FullName']}? \u0417\u0430 \u043d\u0430\u044f\u0432\u043d\u043e\u0441\u0442\u0456 \u0456\u0441\u0442\u043e\u0440\u0456\u0457 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0431\u0443\u0434\u0435 \u0430\u0440\u0445\u0456\u0432\u043e\u0432\u0430\u043d\u043e. \u0410\u043a\u0442\u0438\u0432\u043d\u0456 \u0441\u0435\u0441\u0456\u0457 \u0437\u0430\u0432\u0435\u0440\u0448\u0430\u0442\u044c\u0441\u044f.",parent=self.root):
            r=send('DELETE_STUDENT',StudentId=student['Id']); self.refresh(); self.status.set(r['Message'])
    def block_student(self,blocked):
        student=self.selected_student()
        action='\u0417\u0430\u0431\u043b\u043e\u043a\u0443\u0432\u0430\u0442\u0438' if blocked else '\u0420\u043e\u0437\u0431\u043b\u043e\u043a\u0443\u0432\u0430\u0442\u0438'
        if messagebox.askyesno('\u041f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d\u043d\u044f',f"{action} \u043e\u0431\u043b\u0456\u043a\u043e\u0432\u0438\u0439 \u0437\u0430\u043f\u0438\u0441 {student['FullName']}?",parent=self.root):
            r=send('BLOCK_STUDENT' if blocked else 'UNBLOCK_STUDENT',StudentId=student['Id']); self.refresh(); self.status.set(r['Message'])
    def in_dialog(self):
        students=self.data['STUDENTS'];rooms=self.data['ROOMS']
        def action(w):
            if min(x.current() for x in w)<0:raise ValueError('\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430 \u0442\u0430 \u043a\u0456\u043c\u043d\u0430\u0442\u0443.')
            return send('CHECK_IN',StudentId=students[w[0].current()]['Id'],RoomId=rooms[w[1].current()]['Id'])
        return self.dialog('\u041f\u043e\u0441\u0435\u043b\u0435\u043d\u043d\u044f \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430',[('\u0421\u0442\u0443\u0434\u0435\u043d\u0442',[f"{s['FullName']} / {s['Card']}" for s in students]),('\u041a\u0456\u043c\u043d\u0430\u0442\u0430',[f"{r['Number']} (\u0432\u0456\u043b\u044c\u043d\u043e: {r['Free']})" for r in rooms])],action)
    def checkout(self):
        self.tabs.select(2);sel=self.trees['SETTLEMENTS'].selection()
        if not sel:raise ValueError('\u041e\u0431\u0435\u0440\u0456\u0442\u044c \u0430\u043a\u0442\u0438\u0432\u043d\u0435 \u043f\u043e\u0441\u0435\u043b\u0435\u043d\u043d\u044f.')
        if messagebox.askyesno('\u041f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d\u043d\u044f','\u0412\u0438\u0441\u0435\u043b\u0438\u0442\u0438 \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430?',parent=self.root):
            r=send('CHECK_OUT',SettlementId=int(sel[0]));self.refresh();self.status.set(r['Message'])
class Login:
    def __init__(self,root):
        self.root=root;root.title('\u0413\u0443\u0440\u0442\u043e\u0436\u0438\u0442\u043e\u043a \u2014 \u0432\u0445\u0456\u0434');root.minsize(1,1);root.geometry('460x350');root.configure(bg='#f1f5f8')
        f=ttk.Frame(root,padding=28);f.pack(fill='both',expand=True)
        ttk.Label(f,text='\u0412\u0445\u0456\u0434 \u0434\u043e \u0441\u0438\u0441\u0442\u0435\u043c\u0438',font=('Arial',20,'bold')).pack(anchor='w',pady=(0,15))
        ttk.Label(f,text='\u041b\u043e\u0433\u0456\u043d').pack(anchor='w');self.login=ttk.Entry(f);self.login.pack(fill='x',pady=(2,8))
        ttk.Label(f,text='\u041f\u0430\u0440\u043e\u043b\u044c').pack(anchor='w');self.password=ttk.Entry(f,show='*');self.password.pack(fill='x',pady=(2,12))
        ttk.Button(f,text='\u0423\u0432\u0456\u0439\u0442\u0438',command=self.enter).pack(fill='x',pady=3)
        ttk.Button(f,text='\u0420\u0435\u0454\u0441\u0442\u0440\u0430\u0446\u0456\u044f \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430',command=self.register).pack(fill='x',pady=3)
        self.login.focus_set()
    def enter(self):
        global TOKEN,USER
        try:
            USER=send('LOGIN',Login=self.login.get(),Password=self.password.get())['Data'];TOKEN=USER['Token']
            for child in self.root.winfo_children():child.destroy()
            App(self.root)
        except Exception as e:messagebox.showerror('\u041f\u043e\u043c\u0438\u043b\u043a\u0430',str(e),parent=self.root)
    def register(self):
        d=tk.Toplevel(self.root);d.title('\u0420\u0435\u0454\u0441\u0442\u0440\u0430\u0446\u0456\u044f \u0441\u0442\u0443\u0434\u0435\u043d\u0442\u0430');d.geometry('460x440');d.transient(self.root);d.grab_set();f=ttk.Frame(d,padding=20);f.pack(fill='both',expand=True);w={}
        for key,label in [('Login','\u041b\u043e\u0433\u0456\u043d (\u043b\u0430\u0442\u0438\u043d\u0438\u0446\u0435\u044e)'),('Password','\u041f\u0430\u0440\u043e\u043b\u044c (\u0432\u0456\u0434 8 \u0441\u0438\u043c\u0432\u043e\u043b\u0456\u0432)'),('FullName','\u041f\u0406\u0411'),('GroupName','\u0413\u0440\u0443\u043f\u0430'),('Card','\u0421\u0442\u0443\u0434\u0435\u043d\u0442\u0441\u044c\u043a\u0438\u0439 \u043a\u0432\u0438\u0442\u043e\u043a')]:
            ttk.Label(f,text=label).pack(anchor='w');entry=ttk.Entry(f,show='*' if key=='Password' else '');entry.pack(fill='x',pady=(2,8));w[key]=entry
        def save():
            try:
                r=send('REGISTER',**{k:e.get() for k,e in w.items()});d.destroy();messagebox.showinfo('\u0420\u0435\u0454\u0441\u0442\u0440\u0430\u0446\u0456\u044f',r['Message'],parent=self.root)
            except Exception as e:messagebox.showerror('\u041f\u043e\u043c\u0438\u043b\u043a\u0430',str(e),parent=d)
        ttk.Button(f,text='\u0417\u0430\u0440\u0435\u0454\u0441\u0442\u0440\u0443\u0432\u0430\u0442\u0438\u0441\u044f',command=save).pack(fill='x')
if __name__=='__main__':
    root=tk.Tk();Login(root);root.mainloop()
