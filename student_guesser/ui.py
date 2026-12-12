"""Tkinter desktop interface. No web services, images or external packages."""
import tkinter as tk
from tkinter import messagebox
from .engine import Game

BG='#101722'; PANEL='#192536'; FG='#edf3fb'; MUTED='#a8b7cb'; ACCENT='#75d6bf'; BTN='#293b50'

class App:
    def __init__(self, root, dataset, demo=False):
        self.root=root; self.game=Game(dataset); self.demo=demo; self.guess_mode=False; self.won=False
        root.title('Student Guesser v2.0'); root.geometry('900x690'); root.minsize(660, 610); root.configure(bg=BG)
        self.shell=tk.Frame(root,bg=BG); self.shell.pack(fill='both',expand=True,padx=32,pady=22)
        self.render()

    def label(self,parent,text,size=12,color=FG,bold=False,**kwargs):
        return tk.Label(parent,text=text,bg=parent.cget('bg'),fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'),**kwargs)

    def button(self,parent,text,command,primary=False,enabled=True):
        return tk.Button(parent,text=text,command=command,font=('Segoe UI',11,'bold'),bg=ACCENT if primary else BTN,
                         fg=BG if primary else FG,activebackground='#94e7d4' if primary else '#3b506a',activeforeground=BG if primary else FG,
                         relief='flat',bd=0,padx=16,pady=9,cursor='hand2',state='normal' if enabled else 'disabled',disabledforeground='#77859a')

    def restart(self):
        self.game.reset(); self.guess_mode=False; self.won=False; self.render()

    def answer(self,q,answer):
        self.game.answer(q.id,answer); self.render()

    def undo(self):
        self.game.undo(); self.guess_mode=False; self.won=False; self.render()

    def reject(self,name):
        self.game.reject(name); self.guess_mode=False; self.render()

    def confirm(self,name):
        self.won=True; self.guess_mode=True; self.render()

    def show_guess(self):
        self.guess_mode=True; self.render()

    def more(self):
        self.guess_mode=False; self.render(force_question=True)

    def render(self,force_question=False):
        for child in self.shell.winfo_children(): child.destroy()
        rank=self.game.ranking(); q=self.game.next_question(); answered=len(self.game.answers)
        header=tk.Frame(self.shell,bg=BG); header.pack(fill='x')
        self.label(header,'STUDENT GUESSER',24,bold=True).pack(side='left')
        self.label(header,'v2.0  /  LOCAL',11,ACCENT,bold=True).pack(side='right')
        self.label(self.shell,'FICTIONAL DEMO DATA' if self.demo else 'PRIVATE STUDENT DATABASE',10,MUTED).pack(anchor='w',pady=(2,16))
        stats=tk.Frame(self.shell,bg=PANEL,padx=15,pady=10); stats.pack(fill='x')
        for i,(number,label) in enumerate([(answered,'Questions answered'),(len(rank),'Possible candidates'),(len(self.game.dataset.questions)-answered,'Questions unused')]):
            col=tk.Frame(stats,bg=PANEL); col.grid(row=0,column=i,sticky='ew'); stats.grid_columnconfigure(i,weight=1)
            self.label(col,str(number),23,ACCENT,True).pack(); self.label(col,label,10,MUTED).pack()
        progress=tk.Frame(self.shell,bg=BTN,height=5); progress.pack(fill='x',pady=(10,18)); progress.pack_propagate(False)
        fill=tk.Frame(progress,bg=ACCENT); fill.place(relwidth=answered/max(1,len(self.game.dataset.questions)),relheight=1)
        card=tk.Frame(self.shell,bg=PANEL,padx=24,pady=20); card.pack(fill='both',expand=True)
        if not rank:
            self.label(card,'No candidates left',23,bold=True).pack(pady=18)
            self.label(card,'Undo a rejected guess or start again.',12,MUTED).pack()
        elif self.won:
            self.label(card,'GUESS CONFIRMED',11,ACCENT,True).pack(pady=(16,8))
            self.label(card,rank[0].student.name,27,bold=True,wraplength=580).pack()
            self.label(card,f'Finished after {answered} questions.',12,MUTED).pack(pady=14)
        elif self.guess_mode or q is None or (self.game.ready_to_guess() and not force_question):
            top=rank[0]
            self.label(card,'MY BEST GUESS',11,ACCENT,True).pack()
            self.label(card,top.student.name,25,bold=True,wraplength=570).pack(pady=10)
            self.label(card,f'{top.weight:.0%} model weight · {top.known_answers} answered traits known',11,MUTED).pack()
            if len(rank)>1:
                self.label(card,'Other possibilities: '+', '.join(x.student.name for x in rank[1:3]),11,MUTED,wraplength=570,justify='center').pack(pady=8)
            if not q and len(rank)>1:
                self.label(card,'No more informative questions. Some profiles may be incomplete or similar.',10,MUTED,wraplength=560).pack(pady=4)
            row=tk.Frame(card,bg=PANEL); row.pack(pady=12)
            self.button(row,'Correct!',lambda:self.confirm(top.student.name),True).pack(side='left',padx=5)
            self.button(row,'Wrong guess',lambda:self.reject(top.student.name)).pack(side='left',padx=5)
            if q: self.button(card,'Ask another question',self.more).pack(pady=4)
        else:
            self.label(card,f'QUESTION {answered+1:02d}',11,ACCENT,True).pack(pady=(0,8))
            question=self.label(card,q.text,21,bold=True,wraplength=600,justify='center'); question.pack(pady=(8,16),fill='x')
            row=tk.Frame(card,bg=PANEL); row.pack(fill='x')
            for i,(label,value) in enumerate([('Yes','yes'),('Probably yes','probably_yes'),("Don't know",'unknown'),('Probably no','probably_no'),('No','no')]):
                self.button(row,label,lambda v=value:self.answer(q,v),value=='yes').grid(row=i//3,column=i%3,padx=5,pady=5,sticky='ew')
                row.grid_columnconfigure(i%3,weight=1)
            self.label(card,'Questions adapt to your answers. Uncertain answers are allowed.',10,MUTED,wraplength=560).pack(pady=(12,0))
        footer=tk.Frame(self.shell,bg=BG); footer.pack(fill='x',pady=(14,0))
        self.button(footer,'New game',self.restart).pack(side='left')
        self.button(footer,'Undo',self.undo,enabled=bool(self.game.history)).pack(side='left',padx=8)
        self.button(footer,'Guess now',self.show_guess,enabled=bool(rank) and not self.won).pack(side='right')
        self.label(self.shell,'Scores are model weights, not verified probabilities. Data stays on this device.',9,MUTED,wraplength=580).pack(pady=(10,0))

def launch(dataset,demo=False):
    root=tk.Tk(); App(root,dataset,demo); root.mainloop()
