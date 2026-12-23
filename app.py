"""Rarity MAX desktop editor and headless staging CLI."""
import argparse
import base64
import copy
import json
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from PIL import Image, ImageTk
import core

class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("VCVH • Rarity MAX")
        self.geometry("1140x790")
        self.minsize(950,680)
        self.configure(bg="#111720")
        style=ttk.Style(self); style.theme_use("clam")
        style.configure(".",background="#18212e",foreground="#ecf1fb",fieldbackground="#263548",font=("Segoe UI",10))
        style.configure("TButton",background="#293c53",padding=7)
        style.map("TButton",background=[("active","#37637c")])
        style.configure("TNotebook.Tab",padding=(16,9))
        self.p=core.initial_profile(); self.current=None; self.original=None; self.profile_path=None; self.unity_source=None; self.mappings={}
        top=ttk.Frame(self,padding=12); top.pack(fill="x")
        ttk.Label(top,text="RARITY MAX",font=("Segoe UI",23,"bold")).pack(side="left")
        for label,fn in [("Open profile",self.open_profile),("Save profile",self.save_profile),("Read native source",self.read_source),("Stage patch plan",self.stage)]:
            ttk.Button(top,text=label,command=fn).pack(side="right",padx=3)
        self.status=tk.StringVar(value="Ready • editing visual profiles only")
        ttk.Label(self,textvariable=self.status,padding=10).pack(side="bottom",fill="x")
        tabs=ttk.Notebook(self);tabs.pack(fill="both",expand=True,padx=12,pady=(0,8))
        self.editor=ttk.Frame(tabs,padding=12);tabs.add(self.editor,text="Finish studio")
        self.assignment=ttk.Frame(tabs,padding=12);tabs.add(self.assignment,text="Card assignments")
        self.globaltab=ttk.Frame(tabs,padding=12);tabs.add(self.globaltab,text="Global finishes")
        self.make_editor(); self.make_assignments(); self.make_global(); self.refresh()
    def error(self,e):
        messagebox.showerror("Rarity MAX",str(e)); self.status.set("Operation not completed")
    def safe(self,fn):
        try: fn()
        except Exception as e: self.error(e)
    def worker(self,fn,done):
        if getattr(self,"busy",False): return
        self.busy=True
        def run():
            try:
                value=fn(); self.after(0,lambda:finish(value,None))
            except Exception as e: self.after(0,lambda exc=e:finish(None,exc))
        def finish(value,err):
            self.busy=False
            if err: self.error(err)
            else: done(value)
        threading.Thread(target=run,daemon=True).start()
    def make_editor(self):
        left=ttk.Frame(self.editor);left.pack(side="left",fill="y",padx=(0,12))
        ttk.Label(left,text="Finish library").pack(anchor="w")
        self.items=tk.Listbox(left,width=27,height=20,bg="#202d3c",fg="#f0f5ff",selectbackground="#176775",borderwidth=0,exportselection=False)
        self.items.pack(fill="both",expand=True,pady=8);self.items.bind("<<ListboxSelect>>",self.select_preset)
        ttk.Button(left,text="Duplicate / new",command=self.new_preset).pack(fill="x")
        right=ttk.Frame(self.editor);right.pack(side="right",fill="y",padx=(12,0))
        ttk.Label(right,text="Static finish preview").pack(anchor="w")
        self.preview=ttk.Label(right,text="Load your artwork or card canvas",anchor="center",width=32)
        self.preview.pack(fill="both",expand=True,pady=8)
        ttk.Button(right,text="Load preview artwork",command=self.load_preview).pack(fill="x")
        ttk.Button(right,text="Import foil / mask image",command=self.import_pattern).pack(fill="x",pady=4)
        ttk.Button(right,text="Remove imported pattern",command=self.remove_pattern).pack(fill="x")
        ttk.Button(right,text="Export preview PNG",command=self.export_preview).pack(fill="x",pady=4)
        mid=ttk.Frame(self.editor);mid.pack(side="left",fill="both",expand=True)
        self.name=tk.StringVar();self.native=tk.StringVar();self.kind=tk.StringVar();self.colors=tk.StringVar();self.strength=tk.DoubleVar(value=.4)
        for label,var,options in [("Name",self.name,None),("Native material basis",self.native,list(core.STYLE_NAMES)),("Pattern",self.kind,list(core.PATTERNS)),("Palette · comma-separated hex colors",self.colors,None)]:
            ttk.Label(mid,text=label).pack(anchor="w",pady=(8,2))
            w=ttk.Combobox(mid,textvariable=var,values=options,state="readonly") if options else ttk.Entry(mid,textvariable=var)
            w.pack(fill="x")
        ttk.Label(mid,text="Pattern strength").pack(anchor="w",pady=(8,2))
        ttk.Scale(mid,from_=0,to=1,variable=self.strength,command=lambda _:self.update_preview()).pack(fill="x")
        ttk.Label(mid,text="Material floats / RGBA · JSON (native global)").pack(anchor="w",pady=(8,2))
        self.props=tk.Text(mid,height=12,bg="#202d3c",fg="#e4f1fa",insertbackground="white",font=("Consolas",10))
        self.props.pack(fill="both",expand=True)
        ttk.Button(mid,text="Save changes to preset",command=lambda:self.safe(self.commit_preset)).pack(fill="x",pady=7)
        for v in (self.kind,self.colors,self.name): v.trace_add("write",lambda *_:self.update_preview())
    def make_assignments(self):
        ttk.Label(self.assignment,text="Assign one finish to a verified card/art ID. Optional mod ID activates it only when that mod is selected.").pack(anchor="w",pady=5)
        self.card=tk.StringVar(); self.mod=tk.StringVar(); self.finish=tk.StringVar()
        row=ttk.Frame(self.assignment);row.pack(fill="x")
        for label,var in [("Card / art ID",self.card),("Mod ID (optional)",self.mod)]:
            box=ttk.Frame(row);box.pack(side="left",fill="x",expand=True,padx=3)
            ttk.Label(box,text=label).pack(anchor="w");ttk.Entry(box,textvariable=var).pack(fill="x")
        self.assign_combo=ttk.Combobox(row,textvariable=self.finish,state="readonly");self.assign_combo.pack(side="left",padx=5)
        ttk.Button(row,text="Assign / replace",command=lambda:self.safe(self.add_assignment)).pack(side="left")
        self.cardtree=ttk.Treeview(self.assignment,columns=("card","mod","preset"),show="headings")
        for k in ("card","mod","preset"):self.cardtree.heading(k,text=k.title())
        self.cardtree.pack(fill="both",expand=True,pady=10)
        actions=ttk.Frame(self.assignment);actions.pack(fill="x")
        ttk.Button(actions,text="Remove selected",command=self.remove_assignment).pack(side="left")
        ttk.Button(actions,text="Map selected card bundle",command=self.map_card).pack(side="left",padx=5)
        ttk.Button(actions,text="Export local staging plan",command=self.export_plan).pack(side="left")
        ttk.Label(self.assignment,text="Individual v1 route: static artwork foil, not a native per-card shader. Native-only presets require a future verified binding.",wraplength=880).pack(anchor="w",pady=7)
    def make_global(self):
        ttk.Label(self.globaltab,text="Change shared native style slots. This affects every card using that slot.").pack(anchor="w",pady=5)
        self.slot=tk.StringVar(value="normal");self.global_finish=tk.StringVar()
        row=ttk.Frame(self.globaltab);row.pack(fill="x")
        ttk.Combobox(row,textvariable=self.slot,values=list(core.STYLE_NAMES),state="readonly").pack(side="left")
        self.global_combo=ttk.Combobox(row,textvariable=self.global_finish,state="readonly");self.global_combo.pack(side="left",padx=6)
        ttk.Button(row,text="Assign slot",command=lambda:self.safe(self.add_global)).pack(side="left")
        ttk.Button(row,text="All Royal",command=self.all_royal).pack(side="left",padx=5)
        self.globaltree=ttk.Treeview(self.globaltab,columns=("slot","preset"),show="headings")
        for k in ("slot","preset"):self.globaltree.heading(k,text=k.title())
        self.globaltree.pack(fill="both",expand=True,pady=10)
        ttk.Button(self.globaltab,text="Remove selected",command=self.remove_global).pack(anchor="w")
    def refresh(self):
        keys=list(self.p["presets"])
        self.items.delete(0,"end")
        for k in keys: self.items.insert("end",k+" · "+self.p["presets"][k]["name"])
        self.assign_combo["values"]=keys;self.global_combo["values"]=keys
        if keys:
            self.current=self.current if self.current in keys else keys[0]
            self.items.selection_set(keys.index(self.current));self.show_preset()
            if self.finish.get() not in keys:self.finish.set(keys[0])
            if self.global_finish.get() not in keys:self.global_finish.set(keys[0])
        for tree,rows,fields in [(self.cardtree,self.p["assignments"],("cardId","modId","preset")),(self.globaltree,self.p["global"],("slot","preset"))]:
            tree.delete(*tree.get_children())
            for i,r in enumerate(rows):tree.insert("","end",iid=str(i),values=[r.get(k,"") for k in fields])
    def select_preset(self,_):
        sel=self.items.curselection()
        if sel:self.current=list(self.p["presets"])[sel[0]];self.show_preset()
    def show_preset(self):
        p=self.p["presets"][self.current]
        self.name.set(p["name"]);self.native.set(p["native"]);self.kind.set(p.get("pattern","none"))
        self.colors.set(", ".join(p.get("colors",["#ffffff"])));self.strength.set(p.get("strength",.4))
        self.props.delete("1.0","end");self.props.insert("1.0",json.dumps({k:p.get(k,{}) for k in ("floats","materialColors")},indent=2))
        self.update_preview()
    def draft(self):
        p=copy.deepcopy(self.p["presets"][self.current])
        p.update(name=self.name.get(),native=self.native.get(),pattern=self.kind.get(),colors=[c.strip() for c in self.colors.get().split(",") if c.strip()],strength=self.strength.get())
        return p
    def commit_preset(self):
        p=self.draft(); props=json.loads(self.props.get("1.0","end"))
        for k in ("floats","materialColors"):p[k]=props.get(k,{})
        candidate=copy.deepcopy(self.p);candidate["presets"][self.current]=p
        core.validate_profile(candidate);self.p=candidate;self.refresh();self.status.set("Preset saved in current profile")
    def new_preset(self):
        key=simpledialog.askstring("New finish","Unique preset ID")
        if not key:return
        try:
            core.require_id(key)
            if key in self.p["presets"]:raise ValueError("Preset ID already exists")
            self.p["presets"][key]=copy.deepcopy(self.p["presets"][self.current]);self.p["presets"][key]["name"]=key
            self.current=key;self.refresh()
        except Exception as e:self.error(e)
    def load_preview(self):
        p=filedialog.askopenfilename(filetypes=[("Artwork","*.png *.webp *.jpg *.jpeg")])
        if not p:return
        def load():
            with Image.open(p) as im:
                if im.width*im.height>core.MAX_PIXELS:raise ValueError("Image too large")
                self.original=im.convert("RGBA")
            self.update_preview()
        self.safe(load)
    def update_preview(self):
        if not self.current or self.original is None:return
        try:
            im=self.original.copy();im.thumbnail((300,445),Image.Resampling.LANCZOS)
            p=self.draft()
            if p.get("image") or p.get("pattern")!="none":im=core.bake(im,p)
            self.photo=ImageTk.PhotoImage(im);self.preview.configure(image=self.photo,text="")
        except Exception:pass
    def import_pattern(self):
        p=filedialog.askopenfilename(filetypes=[("Foil image","*.png *.webp *.jpg *.jpeg")])
        if not p:return
        def do():
            if Path(p).stat().st_size>core.MAX_IMAGE:raise ValueError("Image exceeds 8 MiB")
            data=base64.b64encode(Path(p).read_bytes()).decode();core.embedded_image(data)
            self.p["presets"][self.current]["image"]=data;self.update_preview()
        self.safe(do)
    def remove_pattern(self):
        self.p["presets"][self.current].pop("image",None);self.update_preview()
    def export_preview(self):
        if self.original is None:return
        p=filedialog.asksaveasfilename(defaultextension=".png",filetypes=[("PNG","*.png")])
        if p:self.safe(lambda:core.bake(self.original,self.draft()).save(p))
    def add_assignment(self):
        c=core.require_id(self.card.get().strip());m=self.mod.get().strip()
        if m:core.require_id(m)
        self.p["assignments"]=[a for a in self.p["assignments"] if (a["cardId"],a.get("modId",""))!=(c,m)]
        self.p["assignments"].append({"cardId":c,"modId":m,"preset":self.finish.get()});self.refresh()
    def remove_assignment(self):
        keep=set(self.cardtree.selection());self.p["assignments"]=[a for i,a in enumerate(self.p["assignments"]) if str(i) not in keep];self.refresh()
    def map_card(self):
        selected=self.cardtree.selection()
        if len(selected)!=1:
            self.error(ValueError("Select one assignment to map"));return
        cid=self.p["assignments"][int(selected[0])]["cardId"]
        path=filedialog.askopenfilename(title="Choose current winning card bundle")
        if not path:return
        self.status.set("Reading exact texture names…")
        def done(data):
            textures=data["textures"]
            if not textures:
                self.error(ValueError("No Texture2D found"));return
            dialog=tk.Toplevel(self);dialog.title("Choose exact card texture");dialog.geometry("640x420")
            ttk.Label(dialog,text="Select the card artwork texture, not a mask or unrelated object.").pack(padx=8,pady=8)
            li=tk.Listbox(dialog,bg="#202d3c",fg="#f0f5ff",exportselection=False);li.pack(fill="both",expand=True,padx=8)
            for t in textures:li.insert("end",t["asset"]+"  |  "+t["name"])
            def accept():
                sel=li.curselection()
                if len(sel)!=1:return
                t=textures[sel[0]]
                import hashlib
                output="card-"+hashlib.sha256(cid.encode()).hexdigest()[:16]
                self.mappings[cid]={"cardId":cid,"source":str(Path(path).resolve()),"output":output,"texture":t["name"],"asset":t["asset"]}
                self.status.set("Mapped card "+cid+" to "+t["name"]);dialog.destroy()
            ttk.Button(dialog,text="Use selected texture",command=accept).pack(pady=8)
        self.worker(lambda:core.inventory(path),done)
    def export_plan(self):
        if not self.profile_path:
            self.error(ValueError("Save the profile first"));return
        active=simpledialog.askstring("Active mods","Comma-separated active mod IDs (leave blank for independent cards)")
        if active is None:return
        path=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("JSON","*.json")])
        if not path:return
        plan={"version":core.VERSION,"profiles":[str(Path(self.profile_path).resolve())],"activeMods":[x.strip() for x in active.split(",") if x.strip()],"cards":[m for cid,m in self.mappings.items() if any(a["cardId"]==cid for a in self.p["assignments"])]}
        if self.unity_source:plan["unity"]={"source":str(Path(self.unity_source).resolve()),"output":"data.unity3d"}
        self.safe(lambda:(core.write_json(path,plan),self.status.set("Local plan saved (uses saved profile revision)")))
    def add_global(self):
        s=self.slot.get();self.p["global"]=[a for a in self.p["global"] if a["slot"]!=s]+[{"slot":s,"preset":self.global_finish.get()}];self.refresh()
    def remove_global(self):
        keep=set(self.globaltree.selection());self.p["global"]=[a for i,a in enumerate(self.p["global"]) if str(i) not in keep];self.refresh()
    def all_royal(self):
        if messagebox.askyesno("All Royal","Set all shared native style slots to Royal? This is a global effect."):
            self.p["global"]=[{"slot":s,"preset":"native-royal"} for s in core.STYLE_NAMES];self.refresh()
    def open_profile(self):
        path=filedialog.askopenfilename(filetypes=[("Rarity profile","*.vcvhrare *.json")])
        if path:
            def load():
                self.p=core.validate_profile(core.read_json(path));self.profile_path=path;self.mappings={};self.current=None;self.refresh()
            self.safe(load)
    def save_profile(self):
        path=filedialog.asksaveasfilename(defaultextension=".vcvhrare",filetypes=[("Rarity profile","*.vcvhrare")])
        if path:
            def save():
                self.commit_preset();core.write_json(path,self.p);self.profile_path=path;self.status.set("Profile saved: "+Path(path).name)
            self.safe(save)
    def read_source(self):
        path=filedialog.askopenfilename(title="Select current CLEAN data.unity3d")
        if not path:return
        self.status.set("Reading native materials…")
        def done(data):
            self.unity_source=path
            for slot,v in data["native"].items():
                key="source-"+slot
                self.p["presets"][key]={"name":v["name"]+" (source)", "native":slot,"floats":v["floats"],"materialColors":v["materialColors"]}
            self.refresh()
            self.status.set("Source slots identified: "+(", ".join(data["native"]) or "none; missing or ambiguous"))
        self.worker(lambda:core.inventory(path),done)
    def stage(self):
        plan=filedialog.askopenfilename(title="Select trusted manager plan JSON",filetypes=[("JSON","*.json")])
        if not plan:return
        dest=filedialog.asksaveasfilename(title="New staging DIRECTORY name (not a file)")
        if not dest:return
        self.status.set("Staging bundles; game files are untouched…")
        self.worker(lambda:core.compose(core.read_json(plan),dest),lambda val:self.status.set(f"Staged {len(val['outputs'])} bundle(s). Receipt in {dest}"))

def main():
    if len(sys.argv)==1: Studio().mainloop();return
    parser=argparse.ArgumentParser(description="Rarity MAX staging engine")
    subs=parser.add_subparsers(dest="cmd",required=True)
    p=subs.add_parser("inspect");p.add_argument("source");p.add_argument("--output",required=True)
    p=subs.add_parser("compose");p.add_argument("--plan",required=True);p.add_argument("--output",required=True)
    p=subs.add_parser("new-profile");p.add_argument("--output",required=True)
    a=parser.parse_args()
    try:
        if a.cmd=="inspect":core.write_json(a.output,core.inventory(a.source))
        elif a.cmd=="compose": print(json.dumps(core.compose(core.read_json(a.plan), a.output),ensure_ascii=False))
        else:core.write_json(a.output,core.initial_profile())
    except Exception as e:
        print(f"Rarity MAX: {e}",file=sys.stderr);sys.exit(1)

if __name__=="__main__":main()
