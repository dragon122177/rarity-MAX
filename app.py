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
import catalog
import native_evidence
import native_route
import custom_engine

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
        self.p=core.initial_profile(); self.current=None; self.original=None; self.profile_path=None; self.unity_source=None; self.source_slots=[]; self.source_properties={}; self.mappings={}; self.catalog=None; self.search_job=None
        top=ttk.Frame(self,padding=12); top.pack(fill="x")
        ttk.Label(top,text="RARITY MAX",font=("Segoe UI",23,"bold")).pack(side="left")
        for label,fn in [("New",self.new_profile),("Open profile",self.open_profile),("Save profile",self.save_profile),("Read native source",self.read_source),("Stage patch plan",self.stage),("Stage custom batch",self.stage_custom_batch)]:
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
        ttk.Button(left,text="Import Unity finish reference",command=lambda:self.read_source(reference=True)).pack(fill="x",pady=5)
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
        ttk.Label(mid,text="Shader floats / RGBA / textureProperty · JSON").pack(anchor="w",pady=(8,2))
        self.props=tk.Text(mid,height=12,bg="#202d3c",fg="#e4f1fa",insertbackground="white",font=("Consolas",10))
        self.props.pack(fill="both",expand=True)
        self.textures=tk.StringVar(value="")
        ttk.Label(mid,textvariable=self.textures,wraplength=470).pack(anchor="w",pady=(3,0))
        self.native.trace_add("write",lambda *_:self.show_texture_properties())
        ttk.Button(mid,text="Save changes to preset",command=lambda:self.safe(self.commit_preset)).pack(fill="x",pady=7)
        for v in (self.kind,self.colors,self.name): v.trace_add("write",lambda *_:self.update_preview())
    def make_assignments(self):
        ttk.Label(self.assignment,text="Card catalog · select any card, standard or Overframe. No installed artwork mod required.").pack(anchor="w",pady=4)
        picker=ttk.Frame(self.assignment);picker.pack(fill="x",pady=4)
        ttk.Button(picker,text="Open Studio catalog",command=self.open_catalog).pack(side="left")
        self.query=tk.StringVar();ttk.Entry(picker,textvariable=self.query,width=28).pack(side="left",padx=6,fill="x",expand=True)
        self.desc=tk.BooleanVar();self.fav=tk.BooleanVar();self.of=tk.BooleanVar()
        for name,var in [("Description",self.desc),("Favorites",self.fav),("Overframes only",self.of)]:
            ttk.Checkbutton(picker,text=name,variable=var,command=self.schedule_search).pack(side="left",padx=3)
        self.query.trace_add("write",lambda *_:self.schedule_search())
        ttk.Label(self.assignment,text="Search by name, card/art ID, 3–8 hex bundle characters or pasted bundle path").pack(anchor="w")
        self.results=ttk.Treeview(self.assignment,columns=("name","id","bundle","type"),show="headings",height=9,selectmode="extended")
        for k,label,w in [("name","Card",460),("id","ID",90),("bundle","Bundle",110),("type","Status",120)]:
            self.results.heading(k,text=label);self.results.column(k,width=w,minwidth=60)
        self.results.pack(fill="both",expand=True,pady=5)
        self.result_rows={}
        row=ttk.Frame(self.assignment);row.pack(fill="x",pady=5)
        self.mod=tk.StringVar();self.finish=tk.StringVar();self.mode=tk.StringVar(value="native");self.original_rarity=tk.StringVar(value="normal")
        ttk.Label(row,text="Finish").pack(side="left")
        self.assign_combo=ttk.Combobox(row,textvariable=self.finish,state="readonly",width=21)
        self.assign_combo.pack(side="left",padx=4)
        ttk.Combobox(row,textvariable=self.mode,values=["static","native"],state="readonly",width=9).pack(side="left")
        ttk.Label(row,text="Replace").pack(side="left",padx=(8,2))
        ttk.Combobox(row,textvariable=self.original_rarity,values=core.ORIGINAL_RARITIES,state="readonly",width=15).pack(side="left")
        ttk.Button(row,text="Assign selected cards",command=lambda:self.safe(self.add_assignment)).pack(side="right",padx=5)
        ttk.Label(self.assignment,text="Selected deck / mod assignments").pack(anchor="w")
        self.cardtree=ttk.Treeview(self.assignment,columns=("name","card","bundle","mod","preset","mode","original"),show="headings",height=9)
        for k,label,w in [("name","Card",240),("card","ID",65),("bundle","Bundle",100),("mod","Linked mod",115),("preset","Rarity",170),("mode","Route",75),("original","Replace",105)]:
            self.cardtree.heading(k,text=label);self.cardtree.column(k,width=w,minwidth=55)
        self.cardtree.pack(fill="both",expand=True,pady=5)
        actions=ttk.Frame(self.assignment);actions.pack(fill="x")
        ttk.Button(actions,text="Remove selected",command=self.remove_assignment).pack(side="left")
        ttk.Button(actions,text="Map local bundle",command=self.map_card).pack(side="left",padx=5)
        ttk.Button(actions,text="Export local plan",command=self.export_plan).pack(side="left")
        ttk.Button(actions,text="Export rarity mod",command=lambda:self.safe(self.export_rarity)).pack(side="right")
        ttk.Label(self.assignment,text="Experimental custom stage uses only free Manga routes and native shader properties. Patterns and extra shaders are not supported. No live install.",wraplength=880).pack(anchor="w",pady=4)
    def open_catalog(self):
        master=filedialog.askopenfilename(title="Artistic Studio database.db",filetypes=[("SQLite catalog","*.db"),("All files","*.*")])
        if not master:return
        user=Path(master).with_name("user.db")
        if not user.is_file():
            user=None
            if messagebox.askyesno("Optional user state","Load an existing Studio user.db for favorites, modded names and Overframe filters?"):
                user=filedialog.askopenfilename(title="Artistic Studio user.db",filetypes=[("SQLite database","*.db")]) or None
        self.status.set("Opening read-only card catalog…")
        def done(c):
            self.catalog=c;self.search_catalog();self.status.set(f"Studio catalog loaded: {len(c.cards)} cards (read-only)")
        self.worker(lambda:catalog.Catalog(master,user),done)
    def schedule_search(self):
        if self.search_job is not None:self.after_cancel(self.search_job)
        self.search_job=self.after(250,self.search_catalog)
    def search_catalog(self):
        self.search_job=None
        if self.catalog is None:return
        self.results.delete(*self.results.get_children());self.result_rows={}
        cards=self.catalog.search(self.query.get(),self.desc.get(),self.fav.get(),self.of.get())
        for i,c in enumerate(cards):
            key=str(i);self.result_rows[key]=c
            self.results.insert("","end",iid=key,values=(c.modded_name or c.name,c.card_id,c.bundle,"Overframe" if c.overframe else "Card"))
    def export_rarity(self):
        indices=[int(i) for i in self.cardtree.selection()] or None
        if indices is None and not messagebox.askyesno("Export deck","No rows highlighted. Export all assigned cards?"):return
        self.commit_preset()
        name=simpledialog.askstring("Export rarity mod","Deck / mod name")
        if not name:return
        pkg=core.export_card_mod(self.p,name,indices)
        pending=[a for a in pkg["assignments"] if a.get("mode","static")=="native"]
        if pending and not messagebox.askyesno("Native intents",f"{len(pending)} native recipes will be exported independently. Live installation is not enabled; experimental staging has limited material routes. Continue?"):
            return
        path=filedialog.asksaveasfilename(defaultextension=".vcvhrare",filetypes=[("VCVH Rarity Mod","*.vcvhrare")])
        if path:core.write_json(path,pkg);self.status.set(f"Exported {len(pkg['assignments'])} selected-card recipes (no shared Unity changes)")
    def stage_custom_batch(self):
        batch=filedialog.askopenfilename(title="Select reviewed Mod Manager rarity batch",filetypes=[("VCVH rarity batch","*.vcvhrare-batch")])
        if not batch:return
        source=filedialog.askopenfilename(title="Current clean data.unity3d",filetypes=[("Unity bundle","*.unity3d")])
        if not source:return
        metadata=filedialog.askopenfilename(title="Matching original global-metadata.dat",filetypes=[("IL2CPP metadata","*.dat")])
        if not metadata:return
        assembly=filedialog.askopenfilename(title="Matching original GameAssembly.dll (read-only)",filetypes=[("DLL","*.dll")])
        if not assembly:return
        parent=filedialog.askdirectory(title="Choose parent for NEW custom-stage folder")
        if not parent:return
        dest=Path(parent)/"custom-stage"
        if not messagebox.askyesno("Experimental custom staging","Up to two unused Manga routes; native properties only. Does not install or prove rendering. Source and DLL will remain unchanged. Continue?"):return
        self.status.set("Staging custom material candidate...")
        self.worker(lambda:custom_engine.stage_batch(source,batch,dest,metadata,assembly),
                    lambda r:self.status.set(f"Candidate staged: {len(r['designs'])} custom designs. Review receipt.json; not installed."))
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
        buttons=ttk.Frame(self.globaltab);buttons.pack(fill="x")
        ttk.Button(buttons,text="Remove selected",command=self.remove_global).pack(side="left")
        ttk.Button(buttons,text="Export global rarity mod",command=lambda:self.safe(self.export_global_rarity)).pack(side="right")
    def export_global_rarity(self):
        indices=[int(i) for i in self.globaltree.selection()] or None
        if indices is None and not messagebox.askyesno("Export shared finishes","Export all configured shared finishes? These target every card using the selected original slots."):return
        self.commit_preset()
        name=simpledialog.askstring("Global rarity mod","Mod name")
        if not name:return
        pkg=core.export_global_mod(self.p,name,indices)
        path=filedialog.asksaveasfilename(defaultextension=".vcvhrare",filetypes=[("VCVH Rarity Mod","*.vcvhrare")])
        if path:core.write_json(path,pkg);self.status.set("Exported explicit global finish recipes; no game files changed")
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
        for tree,rows,fields in [(self.cardtree,self.p["assignments"],("displayName","cardId","bundle","modId","preset","mode","originalRarity")),(self.globaltree,self.p["global"],("slot","preset"))]:
            tree.delete(*tree.get_children())
            for i,r in enumerate(rows):tree.insert("","end",iid=str(i),values=[r.get(k,"static" if k=="mode" else r.get("cardId","") if k=="displayName" else "—" if k=="originalRarity" else "") for k in fields])
    def select_preset(self,_):
        sel=self.items.curselection()
        if sel:self.current=list(self.p["presets"])[sel[0]];self.show_preset()
    def show_texture_properties(self):
        names=self.source_properties.get(self.native.get(),[])
        self.textures.set("Native texture properties: "+", ".join(names) if names else "")
    def show_preset(self):
        p=self.p["presets"][self.current]
        self.name.set(p["name"]);self.native.set(p["native"]);self.kind.set(p.get("pattern","none"))
        self.colors.set(", ".join(p.get("colors",["#ffffff"])));self.strength.set(p.get("strength",.4))
        self.props.delete("1.0","end");self.props.insert("1.0",json.dumps({k:p.get(k,{}) for k in ("floats","materialColors")}|({"textureProperty":p["textureProperty"]} if "textureProperty" in p else {}),indent=2))
        self.update_preview()
    def draft(self):
        p=copy.deepcopy(self.p["presets"][self.current])
        p.update(name=self.name.get(),native=self.native.get(),pattern=self.kind.get(),colors=[c.strip() for c in self.colors.get().split(",") if c.strip()],strength=self.strength.get())
        return p
    def commit_preset(self):
        p=self.draft(); props=json.loads(self.props.get("1.0","end"))
        for k in ("floats","materialColors"):p[k]=props.get(k,{})
        if props.get("textureProperty"):p["textureProperty"]=props["textureProperty"]
        else:p.pop("textureProperty",None)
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
        cards=[self.result_rows[i] for i in self.results.selection()]
        if not cards:raise ValueError("Select one or more cards from the catalog")
        m=self.mod.get().strip()
        if m:core.require_id(m)
        mode=self.mode.get();preset=self.p["presets"][self.finish.get()]
        if mode=="native" and m:raise ValueError("Native recipes are independent of artwork mods")
        if mode=="static" and preset.get("pattern","none")=="none" and not preset.get("image"):
            raise ValueError("Choose a static pattern preset, or select native intent")
        if any(not c.bundle for c in cards):
            raise ValueError("A selected card does not have a verified catalog bundle code")
        for c in cards:
            a={"cardId":c.card_id,"displayName":c.name,"bundle":c.bundle,"preset":self.finish.get(),"mode":mode,"modId":m}
            if mode=="native":a["originalRarity"]=self.original_rarity.get()
            if c.art_id.isdecimal():a["artId"]=c.art_id
            if c.overframe_bundle:a["overframeBundle"]=c.overframe_bundle
            self.p["assignments"]=[x for x in self.p["assignments"] if (x["cardId"],x.get("modId",""),x.get("mode","static"),x.get("originalRarity"))!=(c.card_id,m,mode,a.get("originalRarity"))]
            if mode=="native":
                self.p["assignments"]=[x for x in self.p["assignments"] if not (x["cardId"]==c.card_id and x.get("mode")=="native" and not x.get("originalRarity"))]
            self.p["assignments"].append(a)
        self.refresh();self.status.set(f"Assigned {len(cards)} cards")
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
        if self.p.get("scope")=="cards":raise ValueError("A card-only mod cannot edit shared styles")
        s=self.slot.get();self.p["global"]=[a for a in self.p["global"] if a["slot"]!=s]+[{"slot":s,"preset":self.global_finish.get()}];self.refresh()
    def remove_global(self):
        keep=set(self.globaltree.selection());self.p["global"]=[a for i,a in enumerate(self.p["global"]) if str(i) not in keep];self.refresh()
    def all_royal(self):
        if self.p.get("scope")=="cards":self.error(ValueError("A card-only mod cannot edit shared styles"));return
        if "native-royal" not in self.p["presets"]:self.error(ValueError("Native Royal preset not in this profile"));return
        if messagebox.askyesno("All Royal","Set all shared native style slots to Royal? This is a global effect."):
            self.p["global"]=[{"slot":s,"preset":"native-royal"} for s in (self.source_slots or ["normal","glossy","royal","manga-glossy","manga-royal"])];self.refresh()
    def new_profile(self):
        if messagebox.askyesno("New profile","Start a new assignment project? Save your current one first if needed."):
            self.p=core.initial_profile();self.current=None;self.profile_path=None;self.mappings={};self.refresh()
    def open_profile(self):
        path=filedialog.askopenfilename(filetypes=[("Rarity profile","*.vcvhrare *.json")])
        if path:
            def load():
                self.p=core.validate_profile(core.read_json(path));self.p["version"]=core.VERSION;self.p.pop("scope",None);self.profile_path=path;self.mappings={};self.current=None;self.refresh()
            self.safe(load)
    def save_profile(self):
        path=filedialog.asksaveasfilename(defaultextension=".vcvhrare",filetypes=[("Rarity profile","*.vcvhrare")])
        if path:
            def save():
                self.commit_preset();core.write_json(path,self.p);self.profile_path=path;self.status.set("Profile saved: "+Path(path).name)
            self.safe(save)
    def read_source(self,reference=False):
        path=filedialog.askopenfilename(title="Select extracted reference Unity bundle" if reference else "Select current CLEAN data.unity3d")
        if not path:return
        self.status.set("Reading native materials…")
        def done(data):
            if not reference:self.unity_source=path;self.source_slots=list(data["native"])
            import hashlib
            namespace=hashlib.sha256(str(Path(path).resolve()).encode()).hexdigest()[:8] if reference else "source"
            if not data["native"]:
                self.error(ValueError("No readable, unambiguous native finish materials"));return
            library=core.native_library(data)
            if not reference:self.source_properties={slot:v["textureProperties"] for slot,v in data["native"].items()}
            for preset in library["presets"].values():
                key=namespace+"-"+preset["native"]
                preset["name"]+=(" (reference)" if reference else " (source)")
                self.p["presets"][key]=preset
            self.show_texture_properties()
            self.refresh()
            self.status.set("Source finishes: "+(", ".join(data["native"]) or "none")+
                            " | Unavailable: "+(", ".join(data["unavailable"]) or "none"))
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
    p=subs.add_parser("native-evidence");p.add_argument("sources",nargs="+");p.add_argument("--output",required=True)
    p=subs.add_parser("inspect");p.add_argument("source");p.add_argument("--output",required=True)
    p=subs.add_parser("extract-native");p.add_argument("source");p.add_argument("--output",required=True)
    p=subs.add_parser("compose");p.add_argument("--plan",required=True);p.add_argument("--output",required=True)
    p=subs.add_parser("new-profile");p.add_argument("--output",required=True)
    p=subs.add_parser("compose-cards");p.add_argument("--request",required=True);p.add_argument("--output",required=True)
    p=subs.add_parser("catalog-search");p.add_argument("--database",required=True);p.add_argument("--user-db");p.add_argument("--query",default="");p.add_argument("--output",required=True)
    p=subs.add_parser("export-mod");p.add_argument("--profile",required=True);p.add_argument("--name",required=True);p.add_argument("--output",required=True)
    p=subs.add_parser("export-global");p.add_argument("--profile",required=True);p.add_argument("--name",required=True);p.add_argument("--output",required=True)
    p=subs.add_parser("stage-custom");p.add_argument("source");p.add_argument("profiles",nargs="*");p.add_argument("--batch");p.add_argument("--metadata");p.add_argument("--assembly");p.add_argument("--output",required=True)
    p=subs.add_parser("stage-stock");p.add_argument("source");p.add_argument("profiles",nargs="+");p.add_argument("--metadata");p.add_argument("--output",required=True)
    p=subs.add_parser("compose-global");p.add_argument("--request",required=True);p.add_argument("--output",required=True)
    a=parser.parse_args()
    try:
        if a.cmd=="native-evidence":core.write_json(a.output,native_evidence.inspect_sources(a.sources))
        elif a.cmd=="inspect":core.write_json(a.output,core.inventory(a.source))
        elif a.cmd=="extract-native":core.write_json(a.output,core.native_library(core.inventory(a.source)))
        elif a.cmd=="compose": print(json.dumps(core.compose(core.read_json(a.plan), a.output),ensure_ascii=False))
        elif a.cmd=="compose-cards":
            request=core.read_json(a.request)
            if request.get("version")!=core.VERSION:raise ValueError("Unsupported manager request")
            plan=core.manager_plan(request["profiles"],request.get("activeMods",[]),request["winners"])
            print(json.dumps(core.compose(plan,a.output),ensure_ascii=False))
        elif a.cmd=="catalog-search":
            from dataclasses import asdict
            core.write_json(a.output,[asdict(c) for c in catalog.Catalog(a.database,a.user_db).search(a.query)])
        elif a.cmd=="export-global":core.write_json(a.output,core.export_global_mod(core.read_json(a.profile),a.name))
        elif a.cmd=="stage-custom":
            if bool(a.batch)==bool(a.profiles):raise ValueError("Choose either a reviewed --batch or explicit modules in priority order")
            fn=custom_engine.stage_batch if a.batch else custom_engine.stage
            print(json.dumps(fn(a.source,a.batch or a.profiles,a.output,a.metadata,a.assembly),ensure_ascii=False))
        elif a.cmd=="stage-stock":
            print(json.dumps(native_route.stage(a.source,a.profiles,a.output,a.metadata),ensure_ascii=False))
        elif a.cmd=="compose-global":
            request=core.read_json(a.request)
            if request.get("version")!=core.VERSION:raise ValueError("Unsupported manager request")
            plan=core.global_manager_plan(request["profiles"],request["source"])
            print(json.dumps(core.compose(plan,a.output),ensure_ascii=False))
        elif a.cmd=="export-mod":core.write_json(a.output,core.export_card_mod(core.read_json(a.profile),a.name))
        else:core.write_json(a.output,core.initial_profile())
    except Exception as e:
        print(f"Rarity MAX: {e}",file=sys.stderr);sys.exit(1)

if __name__=="__main__":main()
