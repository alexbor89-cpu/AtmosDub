    def join_window():
        import re as _re
        import subprocess as _sp
        mk_ = tools_map().get("mkvmerge")
        if not mk_ or not os.path.exists(mk_):
            messagebox.showerror("Объединить фрагменты", "Не найден компонент MKVToolNix. Установите его в окне "
                                 "«Инструменты».", parent=root)
            return
        d, f_, bar = dlg_make(root, "Объединить фрагменты", scroll=False)
        J = {"items": [], "busy": False, "proc": None}
        ttk.Label(f_, text="Объединить фрагменты", style="H1.TLabel").pack(anchor="w")
        dlg_wrap(ttk.Label(f_, text="Готовые фрагменты по порядку склеиваются в один файл. Фрагменты должны идти "
                                   "подряд: конец одного — начало следующего.", style="Muted.TLabel",
                          wraplength=sp(640), justify="left")).pack(fill="x", anchor="w", pady=(sp(4), sp(8)))
        mid = ttk.Frame(f_, style="Card.TFrame")
        mid.pack(fill="both", expand=True)
        cols = ("start", "dur", "join", "tracks")
        st_ = ttk.Style()
        st_.configure("Join.Treeview", background=FIELD, fieldbackground=FIELD, foreground=TXT, rowheight=sp(26),
                      borderwidth=0, font="AD.Body")
        st_.map("Join.Treeview", background=[("selected", ACC)], foreground=[("selected", "white")])
        st_.configure("Join.Treeview.Heading", background=HEAD, foreground=TXT, relief="flat", font="AD.Label")
        tv = ttk.Treeview(mid, columns=cols, show="tree headings", height=8, selectmode="browse",
                          style="Join.Treeview")
        tv.heading("#0", text="Файл"); tv.column("#0", width=sp(240), minwidth=sp(120), stretch=True)
        for c_, t_, w_ in (("start", "Начало", 72), ("dur", "Длина", 72), ("join", "Стык с предыдущим", 150),
                           ("tracks", "Дорожки", 170)):
            try:
                w_ = max(sp(w_), int(tv.tk.call("font", "measure", "AD.Label", t_)) + sp(16))
            except Exception:
                w_ = sp(w_)
            tv.heading(c_, text=t_); tv.column(c_, width=w_, minwidth=sp(48), anchor="w", stretch=False)
        tsb = ttk.Scrollbar(mid, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=tsb.set)
        thb = ttk.Scrollbar(mid, orient="horizontal", command=tv.xview)

        def tv_xs(a_, b_):
            thb.set(a_, b_)
            need_ = float(a_) > 0.0 or float(b_) < 1.0
            try:
                if need_ and not thb.winfo_manager():
                    thb.pack(side="bottom", fill="x", before=tv)
                elif not need_ and thb.winfo_manager():
                    thb.pack_forget()
            except Exception:
                pass
        tv.configure(xscrollcommand=tv_xs)
        side = ttk.Frame(mid, style="Card.TFrame")
        side.pack(side="right", fill="y", padx=(sp(8), 0))
        tsb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        status = tk.StringVar(value="")
        st_l_ = dlg_wrap(ttk.Label(f_, textvariable=status, style="Muted.TLabel", wraplength=sp(640), justify="left"))
        st_l_.pack(side="bottom", fill="x", anchor="w", pady=(sp(8), 0), before=mid)
        pbar = ttk.Progressbar(f_, mode="determinate", maximum=100)
        pbar.pack(side="bottom", fill="x", pady=(sp(6), 0), before=st_l_)

        def start_of(p):
            m = _re.findall(r"\[sample (\d+)-(\d\d)-(\d\d)\]", os.path.basename(p))
            return (int(m[-1][0]) * 3600 + int(m[-1][1]) * 60 + int(m[-1][2])) if m else None

        def probe(p):
            try:
                r_ = _sp.run([mk_, "-J", p], stdout=_sp.PIPE, stderr=_sp.DEVNULL, timeout=120,
                             creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0))
                j_ = json.loads(r_.stdout.decode("utf-8", "replace"))
            except Exception:
                return None
            dur = float(j_.get("container", {}).get("properties", {}).get("duration") or 0) / 1e9
            sig = tuple((t.get("type", "?")[:1], t.get("codec", "?")) for t in j_.get("tracks", []))
            return dur, sig

        def tsig(sig):
            v_ = sum(1 for t in sig if t[0] == "v"); a_ = sum(1 for t in sig if t[0] == "a")
            s_ = sum(1 for t in sig if t[0] == "s")
            return f"видео {v_}, звук {a_}, субт. {s_}"

        def check():
            it = J["items"]
            bad = []
            for i, x in enumerate(it):
                x["join"] = ""
                if i == 0:
                    continue
                p_ = it[i - 1]
                if x["sig"] != it[0]["sig"]:
                    x["join"] = "другие дорожки"
                    bad.append(f"«{os.path.basename(x['path'])}» — другой набор дорожек (так не склеить)")
                    continue
                if x["start"] is None or p_["start"] is None:
                    x["join"] = "начало неизвестно"
                    continue
                gap = x["start"] - (p_["start"] + p_["dur"])
                if gap > 1.0:
                    x["join"] = f"разрыв {gap:.0f} с"
                elif gap < -1.0:
                    x["join"] = f"повтор {-gap:.0f} с"
                else:
                    x["join"] = "подряд ✓"
            return (not bad and len(it) >= 2), bad

        def refresh():
            ok_, bad = check()
            tv.delete(*tv.get_children())
            for i, x in enumerate(J["items"]):
                tv.insert("", "end", iid=str(i), text=os.path.basename(x["path"]),
                          values=(fmt_time(x["start"])[:-3] if x["start"] is not None else "—",
                                  fmt_time(x["dur"])[:-3], x["join"], tsig(x["sig"])))
            tot = sum(x["dur"] for x in J["items"])
            gaps = [x["join"] for x in J["items"][1:] if x["join"].startswith(("разрыв", "повтор"))]
            if bad:
                status.set("Не склеить: " + "; ".join(bad))
            elif len(J["items"]) < 2:
                status.set("Добавьте хотя бы два фрагмента.")
            else:
                status.set(f"Фрагментов: {len(J['items'])}, всего {fmt_time(tot)[:-3]}" +
                           (f". Внимание: {', '.join(gaps)} — в готовом файле будет скачок по времени" if gaps
                            else ". Все стыки подряд."))
            b_go.configure(state="normal" if ok_ and not J["busy"] else "disabled")

        def add():
            fs = filedialog.askopenfilenames(parent=d, title="Готовые фрагменты (сэмплы)",
                                             initialdir=settings.get("last_dir"),
                                             filetypes=[("MKV", "*.mkv"), ("Все файлы", "*.*")])
            if not fs:
                return
            fs = [p for p in fs if not any(x["path"] == p for x in J["items"])]
            if not fs:
                return
            status.set("Чтение файлов…")
            b_add.configure(state="disabled")
            q_r = queue.Queue()
            threading.Thread(target=lambda: q_r.put([(p, probe(p)) for p in fs]), daemon=True,
                             name="объединить: чтение").start()

            def got():
                try:
                    res_ = q_r.get_nowait()
                except queue.Empty:
                    if d.winfo_exists():
                        d.after(100, got)
                    return
                if not d.winfo_exists():
                    return
                b_add.configure(state="normal")
                for p, pr in res_:
                    if pr is None:
                        messagebox.showerror("Объединить фрагменты", "Не удалось прочитать файл:\n" + p, parent=d)
                        continue
                    J["items"].append(dict(path=p, start=start_of(p), dur=pr[0], sig=pr[1], join=""))
                J["items"].sort(key=lambda x: (x["start"] is None, x["start"] or 0))
                act_log("объединить", "Фрагменты: " + ", ".join(os.path.basename(x["path"]) for x in J["items"]))
                refresh()
            d.after(100, got)

        def sel():
            s_ = tv.selection()
            return int(s_[0]) if s_ else None

        def move(dlt):
            i = sel()
            if i is None or not (0 <= i + dlt < len(J["items"])):
                return
            it = J["items"]
            it[i], it[i + dlt] = it[i + dlt], it[i]
            refresh(); tv.selection_set(str(i + dlt))

        def remove():
            i = sel()
            if i is None:
                return
            del J["items"][i]
            refresh()

        def out_name():
            it = J["items"]
            b0 = os.path.basename(it[0]["path"])
            stem = _re.sub(r"\s*\[sample [^\]]*\]", "", os.path.splitext(b0)[0]).strip() or "фильм"
            a_ = it[0]["start"]; z_ = it[-1]["start"]
            if a_ is not None and z_ is not None:
                e_ = z_ + it[-1]["dur"]
                tag = f" [{fmt_time(a_)[:-3].replace(':', '-')} – {fmt_time(e_)[:-3].replace(':', '-')}]"
            else:
                tag = " [объединено]"
            return os.path.join(os.path.dirname(it[0]["path"]), stem + tag + ".mkv")

        def go():
            ok_, _ = check()
            if not ok_ or J["busy"]:
                return
            gaps = [x["join"] for x in J["items"][1:] if x["join"].startswith(("разрыв", "повтор"))]
            if gaps and not messagebox.askyesno("Объединить фрагменты", "Не все фрагменты идут подряд: " +
                                                ", ".join(gaps) + ".\nВ готовом файле в этих местах будет скачок. "
                                                "Всё равно склеить?", parent=d):
                return
            dflt = out_name()
            out = filedialog.asksaveasfilename(parent=d, title="Сохранить объединённый файл", defaultextension=".mkv",
                                               initialdir=os.path.dirname(dflt), initialfile=os.path.basename(dflt),
                                               filetypes=[("MKV", "*.mkv")])
            if not out:
                return
            if any(os.path.normcase(os.path.abspath(out)) == os.path.normcase(os.path.abspath(x["path"]))
                   for x in J["items"]):
                messagebox.showerror("Объединить фрагменты", "Нельзя сохранить поверх одного из фрагментов.",
                                     parent=d)
                return
            cmd = [mk_, "--gui-mode", "-o", out]
            for i, x in enumerate(J["items"]):
                if i:
                    cmd.append("+")
                cmd.append(x["path"])
            act_log("объединить", "Склеиваю → " + out)
            J["busy"] = True; b_go.configure(state="disabled"); pbar["value"] = 0
            status.set("Склейка…")
            q_ = queue.Queue()

            def work():
                tail = []
                try:
                    p_ = _sp.Popen(cmd, stdout=_sp.PIPE, stderr=_sp.STDOUT,
                                   creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0))
                    J["proc"] = p_
                    for ln in iter(p_.stdout.readline, b""):
                        s_ = ln.decode("utf-8", "replace").strip()
                        m = _re.search(r"#GUI#progress\s+(\d+)%", s_)
                        if m:
                            q_.put(("p", int(m.group(1))))
                        elif s_:
                            tail.append(s_); tail[:] = tail[-12:]
                    rc = p_.wait()
                    q_.put(("done", rc, "\n".join(tail)))
                except Exception as ex:
                    q_.put(("done", -1, str(ex)))

            def poll():
                try:
                    while True:
                        m = q_.get_nowait()
                        if m[0] == "p":
                            pbar["value"] = m[1]
                        else:
                            J["busy"] = False; J["proc"] = None
                            rc, txt = m[1], m[2]
                            if rc in (0, 1) and os.path.exists(out):
                                pbar["value"] = 100
                                status.set("Готово: " + out + (" (есть предупреждения — подробности в журнале)"
                                                               if rc == 1 else ""))
                                act_log("объединить", f"Готово ({rc}): {out}")
                            else:
                                status.set("Не удалось склеить")
                                act_log("объединить", f"Ошибка {rc}: {txt[-600:]}")
                                messagebox.showerror("Объединить фрагменты", "Не удалось склеить фрагменты "
                                                     "(mkvmerge):\n" + txt[-900:], parent=d)
                            refresh()
                            return
                except queue.Empty:
                    pass
                if d.winfo_exists():
                    d.after(200, poll)

            threading.Thread(target=work, daemon=True, name="объединить").start()
            poll()

        def close_():
            p_ = J.get("proc")
            if p_ is not None and p_.poll() is None:
                if not messagebox.askyesno("Объединить фрагменты", "Склейка ещё идёт. Остановить её и закрыть "
                                           "окно?", parent=d):
                    return
                try: p_.kill()
                except Exception: pass
            d.destroy()

        wch_ = len("Удалить из списка") + 3
        b_add = tip(Btn(side, text="Добавить…", width=wch_, command=add), "Добавить фрагменты фильма (MKV) в список.")
        b_add.pack(anchor="w")
        tip(Btn(side, text="Выше", icon="up", width=wch_, command=lambda: move(-1)), "Поднять выше в списке.").pack(
            anchor="w", pady=(sp(8), 0))
        tip(Btn(side, text="Ниже", icon="down", width=wch_, command=lambda: move(1)),
            "Опустить ниже в списке.").pack(anchor="w", pady=(sp(8), 0))
        tip(Btn(side, text="Удалить из списка", width=wch_, command=remove),
            "Убрать выделенные фрагменты из списка (файлы не удаляются).").pack(anchor="w", pady=(sp(8), 0))
        bar.add(Btn(bar, text="Закрыть", command=close_), right=True)
        b_go = bar.add(Btn(bar, text="Объединить", kind="primary", command=go, state="disabled"), right=True)
        tip(b_go, "Склеить фрагменты списка по порядку в один файл MKV.")
        dlg_keys(d, ok=go, cancel=close_)
        d.protocol("WM_DELETE_WINDOW", close_)
        refresh()
        dlg_show(d, root, w=sp(900), h=sp(520), minw=sp(560), minh=sp(340))
        add()
