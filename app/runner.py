# -*- coding: utf-8 -*-


class Cancelled(Exception):
    pass


class StopByUser(RuntimeError):
    pass


class Runner:

    def __init__(self, log, parent=None):
        self.log = log
        self.cancel = parent.cancel if parent else threading.Event()
        self.procs = parent.procs if parent else set()
        self.lock = parent.lock if parent else threading.Lock()

    def child(self):
        return Runner(self.log, self)

    def check(self):
        if self.cancel.is_set():
            raise Cancelled()

    def spawn(self, cmd, **kw):
        self.check()
        kw.setdefault("stdin", subprocess.DEVNULL)
        act_log("запуск", " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd))
        p = subprocess.Popen(cmd, creationflags=NOWIN, **kw)
        act_log("запуск", f"  pid {p.pid}")
        with self.lock:
            self.procs.add(p)
        return p

    def release(self, p):
        with self.lock:
            self.procs.discard(p)

    def run(self, cmd, on_line=None, cwd=None, quiet=False, idle_timeout=None, stdin=None):
        if not quiet:
            self.log("  $ " + " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd))
        out = []
        p = self.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd,
                       **({"stdin": stdin} if stdin is not None else {}))
        last = {"t": time.time(), "idle": False}
        if idle_timeout:
            def _wd():
                while p.poll() is None:
                    if time.time() - last["t"] > idle_timeout:
                        last["idle"] = True
                        try:
                            p.kill()
                        except Exception:
                            pass
                        return
                    time.sleep(2)
            threading.Thread(target=_wd, daemon=True).start()
        try:
            buf = b""
            while True:
                ch = p.stdout.read1(65536) if hasattr(p.stdout, "read1") else p.stdout.read(4096)
                if not ch:
                    break
                buf += ch
                last["t"] = time.time()
                parts = re.split(rb"[\r\n]", buf)
                buf = parts[-1]
                for part in parts[:-1]:
                    line = part.decode("utf-8", "replace")
                    if line.strip():
                        out.append(line)
                        if on_line:
                            on_line(line)
                if self.cancel.is_set():
                    p.kill()
                    raise Cancelled()
            if buf.strip():
                line = buf.decode("utf-8", "replace")
                out.append(line)
                if on_line:
                    on_line(line)
            code = p.wait()
            if last["idle"]:
                out.append(f"ATMOSDUB_IDLE_TIMEOUT: нет вывода {idle_timeout:.0f} с — процесс остановлен")
        except Cancelled:
            act_log("запуск", f"  pid {p.pid}: остановлено")
            raise
        finally:
            self.release(p)
        act_log("запуск", f"  pid {p.pid}: код {code}, строк вывода {len(out)}" +
                ("" if not out else "; конец:\n" + "\n".join(out[-(8 if code else 3):])))
        self.check()
        return code, "\n".join(out)

    def kill(self):
        self.cancel.set()
        with self.lock:
            procs = list(self.procs)
        for p in procs:
            try:
                if p.poll() is None:
                    p.atmosdub_killed = True
                p.kill()
            except Exception:
                pass

    def killed_by_stop(self, p):
        return self.cancel.is_set() and getattr(p, "atmosdub_killed", False)


def run_parallel(tasks, abort=None):
    errs = []
    def wrap(name, fn):
        try:
            fn()
        except BaseException as ex:
            errs.append((name, ex, traceback.format_exc()))
            if abort and not isinstance(ex, Cancelled):
                abort()
    th = [threading.Thread(target=wrap, args=t, daemon=True) for t in tasks]
    for t in th:
        t.start()
    for t in th:
        t.join()
    real = [e for e in errs if not isinstance(e[1], Cancelled)]
    if real:
        name, ex, tb = real[0]
        if isinstance(ex, StopByUser):
            raise ex
        raise RuntimeError(f"{name}: {ex}") from ex
    for name, ex, tb in errs:
        raise ex
