import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from threading import Thread
from queue import Queue

class Window(tk.Tk):
    """Reusable local form and output editor. No network calls."""
    def __init__(self,title, fields, actions, sample="", multiline=False):
        super().__init__()
        self.title("IT Studio "+title)
        self.geometry("850x650")
        self.minsize(630, 490)
        self.configure(bg="#101722")
        style=ttk.Style(self);style.theme_use("clam")
        style.configure("TFrame", background="#101722")
        style.configure("TLabel", background="#101722", foreground="#e5edf8",font=("Segoe UI",10))
        style.configure("Title.TLabel",font=("Segoe UI",22,"bold"))
        style.configure("TButton",padding=7)
        frame=ttk.Frame(self,padding=20);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text=title,style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame,text="IT Studio   •   Local utility").pack(anchor="w",pady=(0,12))
        form=ttk.Frame(frame);form.pack(fill="x");form.columnconfigure(1,weight=1)
        self.vars={};self.buttons=[]
        for i,(name,label,kind,default) in enumerate(fields):
            ttk.Label(form,text=label).grid(row=i,column=0,sticky="w",pady=4,padx=(0,12))
            var=tk.StringVar(value=default);self.vars[name]=var
            if isinstance(kind,tuple):
                widget=ttk.Combobox(form,textvariable=var,values=kind,state="readonly")
            else:
                widget=ttk.Entry(form,textvariable=var)
            widget.grid(row=i,column=1,sticky="ew",pady=4)
            if kind in ("file","folder","save"):
                def browse(var=var,kind=kind):
                    path=({"file":filedialog.askopenfilename,"folder":filedialog.askdirectory,
                           "save":filedialog.asksaveasfilename}[kind])(parent=self)
                    if path: var.set(path)
                b=ttk.Button(form,text="Browse…",command=browse);b.grid(row=i,column=2,padx=6)
        self.source=None
        if multiline:
            bar=ttk.Frame(frame);bar.pack(fill="x",pady=(8,0))
            ttk.Label(bar,text="Input").pack(side="left")
            ttk.Button(bar,text="Open text file",command=self.open_text).pack(side="right")
            self.source=tk.Text(frame,height=7,wrap="none",undo=True,bg="#1b293c",fg="#edf4ff",insertbackground="white",font=("Consolas",11))
            self.source.pack(fill="both",expand=True,pady=(4,6));self.source.insert("1.0",sample)
        bar=ttk.Frame(frame);bar.pack(fill="x",pady=8)
        self.status=tk.StringVar(value="Ready")
        self.queue=Queue();self.busy=False
        for label, fn, confirm in actions:
            b=ttk.Button(bar,text=label,command=lambda fn=fn,confirm=confirm:self.run(fn,confirm))
            b.pack(side="left",padx=(0,5));self.buttons.append(b)
        tools=ttk.Frame(frame);tools.pack(fill="x")
        ttk.Label(tools,text="Output").pack(side="left")
        if multiline:
            ttk.Button(tools,text="Use output as input",command=self.use_output).pack(side="right")
        ttk.Button(tools,text="Save output",command=self.save_output).pack(side="right")
        ttk.Button(tools,text="Copy",command=self.copy).pack(side="right")
        self.output=tk.Text(frame,height=9,wrap="word",undo=True,bg="#1b293c",fg="#edf4ff",insertbackground="white",font=("Consolas",11))
        self.output.pack(fill="both",expand=True,pady=4)
        ttk.Label(frame,textvariable=self.status,wraplength=790).pack(anchor="w")
        self.after(100,self.poll)
        self.protocol("WM_DELETE_WINDOW",self.close)
    def close(self):
        if self.busy:
            messagebox.showinfo("Working","Wait until the operation finishes.",parent=self)
        else: self.destroy()
    def open_text(self):
        path=filedialog.askopenfilename(parent=self)
        if path:
            try:
                if Path(path).stat().st_size>5_000_000: raise ValueError("Text limit: 5 MB.")
                s=Path(path).read_text(encoding="utf-8-sig")
                self.source.delete("1.0","end");self.source.insert("1.0",s)
            except Exception as e: messagebox.showerror("Open failed",str(e),parent=self)
    def use_output(self):
        self.source.delete("1.0","end");self.source.insert("1.0",self.output.get("1.0","end-1c"))
    def save_output(self):
        path=filedialog.asksaveasfilename(parent=self)
        if path:
            try:
                with open(path,"x",encoding="utf-8",newline="") as f: f.write(self.output.get("1.0","end-1c"))
                self.status.set("Saved "+path)
            except Exception as e: messagebox.showerror("Save failed",str(e),parent=self)
    def copy(self):
        self.clipboard_clear();self.clipboard_append(self.output.get("1.0","end-1c"))
        self.status.set("Output copied")
    def run(self,fn,confirm):
        if self.busy:return
        if confirm and not messagebox.askyesno("Confirm",confirm,parent=self):return
        values={k:v.get() for k,v in self.vars.items()}
        source=self.source.get("1.0","end-1c") if self.source else ""
        self.busy=True
        for b in self.buttons:b.configure(state="disabled")
        self.status.set("Working…")
        def task():
            try:self.queue.put((True,str(fn(values,source))))
            except Exception as e:self.queue.put((False,str(e)))
        Thread(target=task,daemon=True).start()
    def poll(self):
        if not self.queue.empty():
            ok,result=self.queue.get_nowait();self.busy=False
            for b in self.buttons:b.configure(state="normal")
            self.output.delete("1.0","end");self.output.insert("1.0",result)
            self.status.set("Completed" if ok else "Operation failed")
        self.after(100,self.poll)


from core import scan,catalog,duplicates
from threading import Event
cancel=Event()
def run(v,s):
    cancel.clear();return scan(v["db"],v["folder"],v["label"],cancel.is_set)
if __name__=="__main__":
    app=Window("ScanResume",[("db","Catalog database (.sqlite)","save",""),("folder","Drive or folder","folder",""),("label","Unique drive label","entry","Drive A")],
    [("Scan / Resume",run,None),("Saved sessions",lambda v,s:catalog(v["db"]),None),("Cross-drive matches",lambda v,s:duplicates(v["db"]),None)])
    ttk.Button(app,text="Pause scan",command=cancel.set).pack(anchor="w",padx=20,pady=(0,8))
    app.mainloop()
