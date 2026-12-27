import os,queue,threading
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from preflight import groups,tracks,inspect,export

class App:
    def __init__(self,root):
        self.root=root
        root.title('演出前检查 · Mixxx')
        root.geometry('970x560')
        root.minsize(740,400)
        self.events=queue.Queue()
        self.busy=False
        self.rows=[]
        self.db=None
        panel=ttk.Frame(root,padding=18)
        panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='导出前核对曲目标记',font=('Microsoft YaHei UI',16,'bold')).pack(anchor='w')
        ttk.Label(panel,text='仅打开可信曲库，请先退出 Mixxx。只读检查热提示点 1–8、调性和 BPM，不修改音频。匹配结果不涵盖节拍网格、循环或设备兼容性。').pack(anchor='w',pady=8)
        bar=ttk.Frame(panel)
        bar.pack(fill='x')
        self.choose=ttk.Button(bar,text='选择 mixxxdb.sqlite',command=self.pick)
        self.choose.pack(side='left')
        self.box=ttk.Combobox(bar,state='disabled')
        self.box.pack(side='left',expand=True,fill='x',padx=8)
        self.box.bind('<<ComboboxSelected>>',lambda e:self.reset())
        self.scan=ttk.Button(bar,text='开始检查',state='disabled',command=self.start)
        self.scan.pack(side='left')
        self.copy=ttk.Button(bar,text='导出音频和歌单…',state='disabled',command=self.save)
        self.copy.pack(side='right',padx=(8,0))
        self.status=ttk.Label(panel,text='选择曲库，再选择歌单或曲箱。')
        self.status.pack(anchor='w',pady=10)
        self.detail=tk.StringVar()
        ttk.Entry(panel,textvariable=self.detail,state='readonly').pack(side='bottom',fill='x',pady=(8,0))
        tree=self.tree=ttk.Treeview(panel,columns=('status','name','note'),show='headings')
        for c,title,width in [('status','结果',90),('name','文件名',245),('note','核对内容（曲库 / 文件）',540)]:
            tree.heading(c,text=title)
            tree.column(c,width=width,stretch=c!='status')
        tree.tag_configure('有差异',foreground='#ae3500')
        tree.tag_configure('不可导出',foreground='#ae0022')
        tree.tag_configure('已匹配',foreground='#006851')
        scroll=ttk.Scrollbar(panel,command=tree.yview)
        scroll.pack(side='right',fill='y')
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill='both',expand=True)
        tree.bind('<<TreeviewSelect>>',self.select)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.after(100,self.poll)
        local=Path(os.getenv('LOCALAPPDATA',''))/'Mixxx'/'mixxxdb.sqlite'
        if local.is_file():self.open(local)

    def close(self):
        if self.busy:messagebox.showinfo('请稍候','正在检查或复制，请等操作结束后再退出。')
        else:self.root.destroy()

    def select(self,event):
        if self.tree.selection():
            r=self.rows[int(self.tree.selection()[0])]
            self.detail.set(f'{r.path}  |  {r.note}')

    def pick(self):
        path=filedialog.askopenfilename(filetypes=[('Mixxx','*.sqlite'),('所有文件','*')])
        if path:self.open(Path(path))

    def open(self,path):
        try:
            choices=groups(path)
            if not choices:raise ValueError('曲库没有可选的歌单或曲箱。')
        except Exception as e:
            messagebox.showerror('无法打开曲库',str(e));return
        self.db=path
        self.choices=choices
        self.box.configure(values=[f'{k} · {name}  #{num}' for k,num,name in choices],state='readonly')
        self.box.current(0)
        self.scan.configure(state='normal')
        self.reset()

    def reset(self):
        self.rows=[]
        self.tree.delete(*self.tree.get_children())
        self.detail.set(str(self.db))
        self.copy.configure(state='disabled')
        self.status.configure(text='点击「开始检查」。请在调整标记或同步后重新检查。')

    def run(self,fn):
        self.busy=True
        for control in (self.choose,self.scan,self.copy,self.box):control.configure(state='disabled')
        def worker():
            try:self.events.put(('done',fn()))
            except Exception as e:self.events.put(('error',str(e)))
        threading.Thread(target=worker).start()

    def start(self):
        self.reset()
        group=self.choices[self.box.current()]
        self.status.configure(text='正在读取曲库…')
        def work():
            items=tracks(self.db,group)
            results=[]
            for i,item in enumerate(items,1):
                results.append(inspect(item))
                if i%20==0:self.events.put(('progress',f'正在检查 {i} / {len(items)}'))
            return group,items,results
        self.run(work)

    def poll(self):
        self.root.after(100,self.poll)
        while not self.events.empty():
            tag,value=self.events.get()
            if tag=='progress':
                self.status.configure(text=value);continue
            self.busy=False
            self.box.configure(state='readonly')
            for control in (self.choose,self.scan):control.configure(state='normal')
            if tag=='error':
                self.reset()
                messagebox.showerror('操作失败',value+'\n若已开始复制，目标目录可能有不完整文件，请检查后重新操作。')
                continue
            if isinstance(value,tuple):
                self.group,self.snapshot,value=value
                self.rows=value
                for i,r in enumerate(value):
                    self.tree.insert('','end',iid=str(i),values=(r.status,r.path.name if r.path else '缺失',r.note),tags=(r.status,))
                self.status.configure(text=f'共 {len(value)} 首　'+'　'.join(f'{s} {sum(r.status==s for r in value)}' for s in ('已匹配','有差异','待核对','不可导出')))
            else:self.status.configure(text='导出完成：'+str(value))
            if self.rows and all(r.stamp for r in self.rows):self.copy.configure(state='normal')

    def save(self):
        n=sum(r.status!='已匹配' for r in self.rows)
        if n and not messagebox.askyesno('导出前提醒',f'有 {n} 首存在差异或无法确认同步。建议先在 Mixxx 中导出元数据并重新检查。\n\n继续会按原样复制，缺失标记不会自动补齐。仍要继续吗？',default='no'):return
        folder=filedialog.askdirectory(mustexist=True)
        if not folder:return
        dest=Path(folder)/datetime.now().strftime('Mixxx-%Y%m%d-%H%M%S')
        self.status.configure(text='正在复制到 '+str(dest))
        def work():
            if tracks(self.db,self.group)!=self.snapshot:
                raise ValueError('曲库记录已变化，请重新检查。')
            export(self.rows,dest,True)
            return dest
        self.run(work)

if __name__=='__main__':
    root=tk.Tk()
    App(root)
    root.mainloop()
