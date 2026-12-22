# -*- coding: utf-8 -*-

ZLUDA_DIR = os.path.join(TOOLS, "zluda")
ZLUDA_REPO = "lshqqytiger/ZLUDA"
ZLUDA_PIN_VER, ZLUDA_PIN_TAG = "3.9.5", "rel.5e717459179dc272b7d7d23391f0fad66c7459cf"
ZLUDA_TORCH = "2.7.1"
ZLUDA_INDEX = "https://download.pytorch.org/whl/cu118"
ZLUDA_PLAN_NAME = "ZLUDA (AMD через CUDA 11.8)"
ZLUDA_DLL_MAP = {"cublas.dll": "cublas64_11.dll", "cusparse.dll": "cusparse64_11.dll", "cufft.dll": "cufft64_10.dll",
                 "cufftw.dll": "cufftw64_10.dll", "nvrtc.dll": "nvrtc64_112_0.dll"}
ZLUDA_NEED = ("nvcuda.dll", "cublas.dll", "cusparse.dll", "nvrtc.dll")
HIP_SDK_URL = "https://www.amd.com/en/developer/resources/rocm-hub/hip-sdk.html"
_ZL_SAID = {}

def zluda_applicable():
    if not (IS_WIN and has_amd()) or has_nvidia():
        return False
    try:
        gl_ = amd_gfx_list()
    except Exception:
        gl_ = []
    return not _amd_rdna34([g_.split(":")[0].strip().lower() for g_ in gl_])


def _hip_ver(s):
    m_ = re.match(r"(\d+)\.(\d+)", s or "")
    return (int(m_.group(1)), int(m_.group(2))) if m_ else None


def hip_sdk_find(wait=True):
    if not IS_WIN:
        return None
    cands = []
    for k_, v_ in os.environ.items():
        if re.fullmatch(r"HIP_PATH(_\d+)?", k_.upper()) and v_:
            cands.append(v_.strip().strip('"'))
    pf_ = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "AMD", "ROCm")
    try:
        cands += [os.path.join(pf_, d_) for d_ in os.listdir(pf_) if _hip_ver(d_)]
    except OSError:
        pass
    best = None
    for p_ in dict.fromkeys(os.path.normpath(c_) for c_ in cands):
        b_ = os.path.join(p_, "bin")
        if not os.path.isfile(os.path.join(b_, "rocblas.dll")):
            continue
        v_ = _hip_ver(os.path.basename(p_)) or _hip_ver(os.path.basename(os.path.dirname(p_))) or (0, 0)
        if best is None or v_ > best[0]:
            best = (v_, p_, b_)
    if not best:
        return None
    try:
        gl_ = amd_gfx_list() if wait or "l" in _GPUS else []
    except Exception:
        gl_ = []
    gfx_ = None
    if gl_:
        try:
            lib_ = " ".join(os.listdir(os.path.join(best[2], "rocblas", "library"))).lower()
            gfx_ = gl_[0].split(":")[0].strip().lower() in lib_
        except OSError:
            gfx_ = False
    return {"path": best[1], "bin": best[2], "ver": "%d.%d" % best[0], "major": best[0][0], "gfx": gfx_}


def hip_sdk_hint():
    return ("Для видеокарты через ZLUDA нужен AMD HIP SDK для Windows (бесплатный, с сайта AMD; установщику нужны "
            "права администратора): " + HIP_SDK_URL + " — для RX 6000 версия 6.4 (или 6.2). После его установки нажмите "
            "«Скачать» у строки ИИ в «Инструментах» — сборки для видеокарты попробуются ещё раз")


def _zluda_complete(d):
    return bool(d) and all(os.path.isfile(os.path.join(d, f_)) for f_ in ZLUDA_NEED)


def zluda_user_dirs():
    out_ = []
    for p_ in [os.environ.get("ZLUDA", "")] + os.environ.get("PATH", "").split(os.pathsep):
        p_ = (p_ or "").strip().strip('"')
        if p_ and os.path.normpath(p_) != os.path.normpath(ZLUDA_DIR) and _zluda_complete(p_) and p_ not in out_:
            out_.append(p_)
    return out_


def zluda_dir():
    if _zluda_complete(ZLUDA_DIR):
        return ZLUDA_DIR
    u_ = zluda_user_dirs()
    return u_[0] if u_ else None


def zluda_where():
    return ZLUDA_DIR if _zluda_complete(ZLUDA_DIR) else None


def zluda_local_version(p=None):
    return _vers_load().get("zluda") if zluda_where() else None


def _zluda_asset_re(major):
    return r"^ZLUDA-windows-rocm5-amd64\.zip$" if major == 5 else r"^ZLUDA-windows-(?:rocm6-)?amd64\.zip$"


def zluda_builds(major=None, strict=False):
    if major is None:
        h_ = hip_sdk_find()
        major = h_["major"] if h_ else 6
    out_ = []
    bad_ = _vers_load().get("zluda_bad") or []
    try:
        for r_ in _gh_releases(ZLUDA_REPO):
            if r_.get("prerelease") or r_.get("tag_name") in bad_:
                continue
            for a_ in r_.get("assets", []):
                if re.match(_zluda_asset_re(major), a_["name"], re.I):
                    m_ = re.search(r"(\d+\.\d+\.\d+)", r_.get("name") or "")
                    out_.append((m_.group(1) if m_ else r_["tag_name"], a_["browser_download_url"], a_["name"],
                                 r_["tag_name"]))
                    break
            if out_:
                break
    except Exception as ex:
        if strict:
            raise
        act_log("инструменты", f"ZLUDA: выпуски на GitHub не прочитались — {ex}")
    if major < 7 and not any(b_[3] == ZLUDA_PIN_TAG for b_ in out_):
        fn_ = "ZLUDA-windows-rocm5-amd64.zip" if major == 5 else "ZLUDA-windows-rocm6-amd64.zip"
        out_.append((ZLUDA_PIN_VER, f"https://github.com/{ZLUDA_REPO}/releases/download/{ZLUDA_PIN_TAG}/{fn_}", fn_,
                     ZLUDA_PIN_TAG))
    return out_


def _zluda_mark_bad(tag):
    if tag and tag != ZLUDA_PIN_TAG:
        b_ = list(_vers_load().get("zluda_bad") or [])
        if tag not in b_:
            _vers_save("zluda_bad", b_ + [tag])


def zluda_latest():
    b_ = zluda_builds(strict=True)
    if not b_:
        return None, None, None
    v_, u_, f_, t_ = b_[0]
    if _vers_load().get("zluda_tag") == t_:
        v_ = _vers_load().get("zluda") or v_
    return v_, u_, f_


def zluda_download(progress, log, build=None):
    if not IS_WIN:
        raise RuntimeError("ZLUDA нужна только в Windows (в Linux — ROCm или Vulkan)")
    if build is None:
        bl_ = zluda_builds()
        if not bl_:
            raise RuntimeError("ZLUDA: нет подходящей сборки")
        build = bl_[0]
    ver, url, fn, tag = build
    new_ = ZLUDA_DIR + "_new"
    shutil.rmtree(new_, ignore_errors=True)
    arc = os.path.join(TOOLS, fn)
    try:
        http_download(url, arc, progress, log, f"ZLUDA {ver}")
        _unzip(arc, new_)
        for d_, _, fs_ in list(os.walk(new_)):
            if d_ == new_:
                continue
            for f_ in fs_:
                if not os.path.exists(os.path.join(new_, f_)):
                    shutil.move(os.path.join(d_, f_), os.path.join(new_, f_))
        for e_ in os.listdir(new_):
            if os.path.isdir(os.path.join(new_, e_)):
                shutil.rmtree(os.path.join(new_, e_), ignore_errors=True)
        if not _zluda_complete(new_):
            raise RuntimeError("в архиве ZLUDA нет " + ", ".join(f_ for f_ in ZLUDA_NEED
                                                                 if not os.path.isfile(os.path.join(new_, f_))))
        try:
            dir_swap(new_, ZLUDA_DIR)
        except OSError as ex:
            raise RuntimeError(f"папка {ZLUDA_DIR} занята (идёт расчёт ИИ?) — закройте расчёт и повторите: {ex}")
    finally:
        shutil.rmtree(new_, ignore_errors=True)
        try:
            os.remove(arc)
        except OSError:
            pass
    _vers_save("zluda", ver)
    _vers_save("zluda_tag", tag)
    _vers_save("zluda_file", fn)
    _zl_off_reset()
    log(f"ZLUDA {ver} (архив {fn}) → {ZLUDA_DIR}")
    h_ = hip_sdk_find()
    if not h_:
        log("  ! " + hip_sdk_hint())
    return ZLUDA_DIR


def zluda_update(progress, log):
    p_ = zluda_download(progress, log)
    if not zluda_in_use():
        _zluda_switch_ai(progress, log)
        return p_
    R = Runner(log)
    _bandit_env()
    zluda_torch_patch(log)
    ti = bandit_torch_info(R)
    if ti and ti[1]:
        log(f"  ✓ ИИ считает через новую ZLUDA: {ti[2]}")
        return p_
    _zluda_mark_bad(_vers_load().get("zluda_tag"))
    pin_ = [b_ for b_ in zluda_builds() if b_[3] == ZLUDA_PIN_TAG]
    log(f"  ! с новой ZLUDA {_vers_load().get('zluda') or ''} ИИ на видеокарте не считает" +
        (" — ставлю проверенную 3.9.5" if pin_ and _vers_load().get("zluda_tag") != ZLUDA_PIN_TAG else ""))
    if pin_ and _vers_load().get("zluda_tag") != ZLUDA_PIN_TAG:
        p_ = zluda_download(progress, log, pin_[0])
        zluda_torch_patch(log)
    return p_


def _zluda_switch_ai(progress, log):
    st_ = _bstate()
    cpu_ = (st_.get("plan") or [""])[0] == "cpu" or "+cpu" in str(st_.get("torch") or "")
    mids_ = [m_ for m_ in BANDIT_MODELS if bandit_ready(m_)]
    if not (mids_ and bandit_python() and zluda_applicable()):
        return
    if not cpu_ and not zluda_torch_patched():
        log(f"  ИИ уже считает на видеокарте ({(st_.get('plan') or ['?'])[0]}) — на ZLUDA не переводится. ZLUDA "
            f"скачана про запас: если эта сборка перестанет работать, «Проверить» у строки ИИ попробует сборки для "
            f"видеокарты и ZLUDA заново")
        return
    h_ = hip_sdk_find()
    if not h_:
        if zluda_torch_patched():
            log("  ! PyTorch ИИ стоит под ZLUDA, а AMD HIP SDK не найден — сейчас ИИ не запустится и на процессоре. "
                "Нажмите «Скачать» у строки ИИ (PyTorch переставится) или поставьте AMD HIP SDK для Windows "
                f"(бесплатный, с сайта AMD, установщику нужны права администратора): {HIP_SDK_URL} — для RX 6000 "
                "версия 6.4 (или 6.2)")
        else:
            log("  ИИ пока считает на процессоре: ZLUDA без AMD HIP SDK не работает. " + hip_sdk_hint())
        return
    log(f"  AMD HIP SDK {h_['ver']}: {h_['path']}" + _hip_gfx_note(h_))
    log("  ИИ сейчас " + ("на процессоре" if cpu_ else "не на видеокарте") + " — пробую перевести его на видеокарту "
        "через ZLUDA: " + ("PyTorch для CUDA 11.8 уже стоит, заново не скачивается" if zluda_torch_ready() else
                           "PyTorch для CUDA 11.8 (≈3 ГБ, один раз)") +
        ". Не посчитает — останется процессор; сборки PyTorch ROCm при этом не пробуются (их пробует «Скачать» у "
        "строки ИИ)")
    try:
        bandit_install(mids_[0], lambda f, t="": progress(f), log, Runner(log), fix_imports=True, zluda_only=True)
    except Cancelled:
        raise
    except Exception as ex:
        log(f"  ! перевести ИИ на ZLUDA не вышло: {ex}")


def zluda_pick(src):
    if not _zluda_complete(src):
        return False
    new_ = ZLUDA_DIR + "_new"
    shutil.rmtree(new_, ignore_errors=True)
    os.makedirs(new_)
    for f_ in os.listdir(src):
        if f_.lower().endswith((".dll", ".exe")):
            shutil.copy2(os.path.join(src, f_), os.path.join(new_, f_))
    dir_swap(new_, ZLUDA_DIR)
    _vers_save("zluda", None)
    _vers_save("zluda_tag", "")
    _vers_save("zluda_file", "")
    if zluda_in_use():
        zluda_torch_patch()
    return True


def zluda_tip():
    h_ = hip_sdk_find(wait=False)
    t_ = ("Нужна видеокартам AMD Radeon, которые не берут сборки PyTorch ROCm (RX 6000 и более ранние): ИИ считает "
          "на видеокарте через ZLUDA. Сама ставится при установке ИИ, если сборки ROCm не заработали.\n"
          "«Скачать», когда ИИ считает на процессоре, — ещё и одна попытка перевести его на ZLUDA (PyTorch ≈3 ГБ).")
    if not h_:
        t_ += "\n\nНет AMD HIP SDK — без него ZLUDA не работает. Поставьте его (бесплатно, с сайта AMD, нужны права " \
              "администратора): " + HIP_SDK_URL + " — для RX 6000 версия 6.4 (или 6.2)."
    else:
        t_ += f"\n\nAMD HIP SDK {h_['ver']}: {h_['path']}" + (
            "\nВ rocBLAS этого HIP SDK нет ядер для вашей видеокарты — расчёт может не пойти." if h_["gfx"] is False
            else "")
    if zluda_in_use():
        t_ += "\n\nИИ сейчас считает через ZLUDA."
    return t_


def zluda_in_use(st=None):
    if not IS_WIN:
        return False
    st = _bstate() if st is None else st
    return bool(str((st.get("plan") or [""])[0]).startswith("ZLUDA"))


def zluda_env(on=None, stft=None):
    st_ = _bstate()
    if on is None:
        on = zluda_in_use(st_) or zluda_torch_patched()
    zd_ = zluda_dir() if on else None
    h_ = hip_sdk_find() if zd_ else None
    if not (on and zd_ and h_):
        for k_ in ("ATMOSDUB_ZLUDA", "ATMOSDUB_HIP_BIN", "ATMOSDUB_ZLUDA_STFT"):
            os.environ.pop(k_, None)
        return False
    os.environ["ATMOSDUB_ZLUDA"] = zd_
    os.environ["ATMOSDUB_HIP_BIN"] = h_["bin"]
    os.environ["ATMOSDUB_ZLUDA_STFT"] = stft or (st_.get("zluda") or {}).get("stft") or "cpu"
    return True


def _venv_site():
    return os.path.join(BANDIT_VENV, "Lib", "site-packages") if IS_WIN else None


def zluda_torch_patched():
    sp_ = _venv_site()
    if not sp_:
        return False
    try:
        return os.path.getsize(os.path.join(sp_, "torch", "lib", "cublas64_11.dll")) < 16 * 2 ** 20
    except OSError:
        return False


def _torch_dist_ver():
    sp_ = _venv_site()
    try:
        for e_ in os.listdir(sp_) if sp_ else []:
            m_ = re.fullmatch(r"torch-(\d[^-]*)\.dist-info", e_)
            if m_:
                return m_.group(1)
    except OSError:
        pass
    return None


def zluda_torch_ready():
    sp_ = _venv_site()
    return bool(sp_) and _torch_dist_ver() == ZLUDA_TORCH + "+cu118" and \
        os.path.isfile(os.path.join(sp_, "torch", "lib", "cublas64_11.dll"))


def _hip_gfx_note(h):
    try:
        g_ = (amd_gfx_list() or [""])[0].split(":")[0].strip().lower()
    except Exception:
        g_ = ""
    if h.get("gfx") is True:
        return f"; в rocBLAS есть ядра для {g_ or 'видеокарты'}"
    if h.get("gfx") is False:
        return f"; ! в rocBLAS нет ядер для {g_ or 'видеокарты'} — расчёт может не пойти"
    return ""


def zluda_report(log):
    zd_ = os.environ.get("ATMOSDUB_ZLUDA") or zluda_dir()
    v_ = _vers_load()
    if zd_ and os.path.normpath(zd_) == os.path.normpath(ZLUDA_DIR):
        z_ = f"ZLUDA {v_.get('zluda') or '(версия неизвестна)'}" + \
            (f" (архив {v_['zluda_file']})" if v_.get("zluda_file") else "") + f": {zd_}"
    else:
        z_ = f"ZLUDA (уже стоявшая у вас): {zd_}" if zd_ else "ZLUDA: нет"
    h_ = hip_sdk_find()
    hs_ = f"AMD HIP SDK {h_['ver']}: {h_['path']}" + _hip_gfx_note(h_) if h_ else "AMD HIP SDK: не найден"
    ev_ = [k_ for k_ in ("ATMOSDUB_ZLUDA", "ATMOSDUB_HIP_BIN") if os.environ.get(k_)]
    es_ = ("переменные для Python ИИ заданы (" + ", ".join(ev_) +
           f", stft/istft: {'видеокарта' if os.environ.get('ATMOSDUB_ZLUDA_STFT') == 'gpu' else 'процессор'})"
           if len(ev_) == 2 else "! переменные ZLUDA для Python ИИ не заданы")
    log(f"  {z_}; {hs_}; {es_}")


def zluda_adopt(ti):
    if not (IS_WIN and ti and ti[1] and os.environ.get("ATMOSDUB_ZLUDA")) or zluda_in_use():
        return False
    h_ = hip_sdk_find() or {}
    _bstate_set(plan=[ZLUDA_PLAN_NAME, [f"torch=={ZLUDA_TORCH}"], ZLUDA_INDEX],
                zluda={"dir": os.environ.get("ATMOSDUB_ZLUDA"), "hip": h_.get("ver"),
                       "stft": os.environ.get("ATMOSDUB_ZLUDA_STFT") or "cpu", "ver": _vers_load().get("zluda")},
                torch=ti[0], gpu=ti[2])
    act_log("ИИ", f"PyTorch {ti[0]} считает через ZLUDA ({ti[2]}) — в state.json записан план ZLUDA")
    return True


def zluda_torch_patch(log=lambda t: None, zd=None):
    sp_ = _venv_site()
    zd = zd or zluda_dir()
    if not (sp_ and zd):
        return False
    lib_ = os.path.join(sp_, "torch", "lib")
    if not os.path.isfile(os.path.join(lib_, "cublas64_11.dll")):
        log("  ! PyTorch в окружении ИИ — не сборка для CUDA 11.8: ZLUDA к нему не подходит")
        return False
    try:
        for fn_, txt_ in (("atmosdub_zluda.py", ZLUDA_HOOK_SRC), ("atmosdub_zluda.pth", "import atmosdub_zluda\n")):
            p_ = os.path.join(sp_, fn_)
            if not os.path.isfile(p_) or open(p_, encoding="utf-8").read() != txt_:
                with open(p_, "w", encoding="utf-8") as f:
                    f.write(txt_)
        nv_, keep_ = os.path.join(lib_, "nvrtc64_112_0.dll"), os.path.join(lib_, "nvrtc_cuda.dll")
        if not os.path.isfile(keep_) and os.path.isfile(nv_) and \
                os.path.getsize(nv_) != os.path.getsize(os.path.join(zd, "nvrtc.dll")):
            shutil.copy2(nv_, keep_)
        n_ = 0
        for src_, dst_ in ZLUDA_DLL_MAP.items():
            s_, d_ = os.path.join(zd, src_), os.path.join(lib_, dst_)
            if not os.path.isfile(s_):
                continue
            if os.path.isfile(d_) and os.path.getsize(d_) == os.path.getsize(s_):
                continue
            shutil.copyfile(s_, d_ + ".new")
            os.replace(d_ + ".new", d_)
            n_ += 1
        if n_:
            log(f"  ZLUDA: библиотеки CUDA в PyTorch заменены ({n_})")
        return True
    except OSError as ex:
        log(f"  ! ZLUDA не встала в PyTorch (файлы заняты? закройте расчёт ИИ): {ex}")
        return False


def zluda_torch_unpatch(log=lambda t: None):
    sp_ = _venv_site()
    if not sp_:
        return False
    n_ = 0
    for p_ in (os.path.join(sp_, "torch", "lib", "nvrtc_cuda.dll"), os.path.join(sp_, "atmosdub_zluda.pth"),
               os.path.join(sp_, "atmosdub_zluda.py")):
        try:
            if os.path.isfile(p_):
                os.remove(p_)
                n_ += 1
        except OSError as ex:
            log(f"  ! не удалось убрать {p_}: {ex}")
    if n_:
        log("  ZLUDA: её файлы из окружения ИИ убраны (PyTorch теперь не через неё)")
    if _bstate().get("zluda"):
        _bstate_set(zluda=None)
    return bool(n_)


_DLL_FROM = (
    (r"(rocblas|rocsolver|rocsparse|rocfft|hipfft|hipsparse|hipblas|hipblaslt|hiprtc\w*|amd_comgr\w*|rocm\w*)\.dll",
     "она из AMD HIP SDK"),
    (r"amdhip64(_\d+)?\.dll", "она из драйвера AMD и AMD HIP SDK (amdhip64_6.dll — HIP 6.x, amdhip64_7.dll — HIP 7.x)"),
    (r"(vcruntime140(_1)?|msvcp140(_\w+)?|concrt140|vcomp140)\.dll",
     "она из Microsoft Visual C++ Redistributable 2015–2022 (x64): поставьте его с сайта Microsoft"),
    (r"(nvcuda|nvml)\.dll", "она из ZLUDA (её папка в этот запуск не подключена)"),
    (r"(cublas|cublaslt|cudart|cusparse|cufft|curand|cusolver|nvrtc|cudnn|nvjitlink|libiomp5md)\w*\.dll",
     "она из самого PyTorch (torch\\lib): он установлен не целиком — нажмите «Проверить» у строки ИИ"),
)


def _pe_imports(path):
    import struct
    try:
        with open(path, "rb") as f:
            def rd(o_, n_):
                f.seek(o_)
                return f.read(n_)
            h_ = rd(0, 64)
            if len(h_) < 64 or h_[:2] != b"MZ":
                return None
            pe_ = struct.unpack_from("<I", h_, 0x3C)[0]
            fh_ = rd(pe_, 24)
            if len(fh_) < 24 or fh_[:4] != b"PE\0\0":
                return None
            nsec_, optsz_ = struct.unpack_from("<H", fh_, 6)[0], struct.unpack_from("<H", fh_, 20)[0]
            opt_ = rd(pe_ + 24, optsz_)
            dd_ = 112 if struct.unpack_from("<H", opt_, 0)[0] == 0x20B else 96
            if len(opt_) < dd_ + 16:
                return []
            irva_ = struct.unpack_from("<I", opt_, dd_ + 8)[0]
            if not irva_:
                return []
            st_ = rd(pe_ + 24 + optsz_, 40 * nsec_)
            secs_ = [struct.unpack_from("<IIII", st_, 40 * i_ + 8) for i_ in range(nsec_) if len(st_) >= 40 * i_ + 24]

            def off(rva):
                for vs_, va_, rs_, rp_ in secs_:
                    if va_ <= rva < va_ + max(vs_, rs_):
                        return rva - va_ + rp_
                return None
            o_ = off(irva_)
            out_ = []
            for i_ in range(4096 if o_ is not None else 0):
                d_ = rd(o_ + 20 * i_, 20)
                if len(d_) < 20 or d_ == b"\0" * 20:
                    break
                no_ = off(struct.unpack_from("<I", d_, 12)[0])
                if no_ is not None:
                    out_.append(rd(no_, 260).split(b"\0")[0].decode("latin-1"))
            return out_
    except (OSError, struct.error):
        return None


def dll_missing(path, dirs, depth=3):
    sys_ = os.path.normcase(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32"))
    seen_ = set()

    def walk(p_, lvl_):
        im_ = _pe_imports(p_)
        for n_ in im_ or []:
            ln_ = n_.lower()
            if ln_.startswith(("api-ms-win-", "ext-ms-")) or ln_ in seen_:
                continue
            seen_.add(ln_)
            q_ = next((os.path.join(d_, n_) for d_ in [os.path.dirname(p_)] + list(dirs)
                       if d_ and os.path.isfile(os.path.join(d_, n_))), None)
            if not q_:
                return [os.path.basename(p_), n_]
            if lvl_ < depth and os.path.normcase(os.path.dirname(q_)) != sys_:
                r_ = walk(q_, lvl_ + 1)
                if r_:
                    return [os.path.basename(p_)] + r_
        return None
    if _pe_imports(path) is None:
        return [], False
    return walk(path, 0) or [], True


def _probe_dll_dirs(lib):
    win_ = os.environ.get("SystemRoot", r"C:\Windows")
    d_ = [lib]
    py_ = bandit_python()
    if py_:
        d_.append(os.path.dirname(py_))
    try:
        with open(os.path.join(BANDIT_VENV, "pyvenv.cfg"), encoding="utf-8") as f:
            m_ = re.search(r"(?m)^home\s*=\s*(.+?)\s*$", f.read())
        if m_:
            d_.append(m_.group(1))
    except OSError:
        pass
    d_ += [os.path.join(win_, "System32"), win_]
    d_ += [os.environ[k_] for k_ in ("ATMOSDUB_HIP_BIN", "ATMOSDUB_ZLUDA") if os.environ.get(k_)]
    d_ += [p_.strip().strip('"') for p_ in os.environ.get("PATH", "").split(os.pathsep) if p_.strip()]
    return d_


def torch_load_diag(o):
    o = o or ""
    zerr_ = [ln_.split("ATMOSDUB_ZLUDA_ERR", 1)[1].strip() for ln_ in o.splitlines() if "ATMOSDUB_ZLUDA_ERR" in ln_]
    zs_ = ("; при подключении ZLUDA: " + "; ".join(zerr_[:3])) if zerr_ else ""
    m_ = re.search(r'Error loading "([^"]+)"', o)
    if not m_:
        if re.search(r"No module named '?torch'?\s*$", o, re.M):
            return None
        ln_ = [x_.strip() for x_ in o.splitlines() if re.match(r"\s*[\w.]*(Error|Exception)\b", x_)]
        return (ln_[-1][:300] + zs_) if ln_ else (zs_[2:] or None)
    p_ = m_.group(1)
    nm_ = os.path.basename(p_.replace("\\", "/"))
    wc_ = re.search(r"WinError (\d+)", o)
    zl_ = nm_.lower() in {v_.lower() for v_ in ZLUDA_DLL_MAP.values()} and zluda_torch_patched()
    out_ = []
    if zl_ and not os.environ.get("ATMOSDUB_ZLUDA"):
        out_.append(f"{nm_} в PyTorch — библиотека ZLUDA, а Python ИИ запущен без ZLUDA" +
                    ("" if hip_sdk_find() else " (не найден AMD HIP SDK — без него такой PyTorch не загружается)"))
    if wc_ and wc_.group(1) == "127":
        out_.append(f"{nm_}: в одной из её библиотек нет нужной функции (WinError 127) — "
                    + ("эта сборка ZLUDA не подходит к установленному AMD HIP SDK" if zl_ else
                       "библиотеки разных версий"))
    else:
        ch_, ok_ = dll_missing(p_, _probe_dll_dirs(os.path.dirname(p_))) if IS_WIN else ([], False)
        if ch_:
            fr_ = next((t_ for r_, t_ in _DLL_FROM if re.fullmatch(r_, ch_[-1], re.I)), "")
            out_.append(f"{nm_} не загружается: не найдена {ch_[-1]}" +
                        (f" (её требует {ch_[-2]})" if len(ch_) > 2 else "") + (f" — {fr_}" if fr_ else ""))
        elif ok_:
            out_.append(f"{nm_} не загружается" + (f" (WinError {wc_.group(1)})" if wc_ else "") +
                        ", хотя все её библиотеки на месте" +
                        (" — вероятно, эта сборка ZLUDA не подходит к AMD HIP SDK или драйверу" if zl_ else ""))
        elif not out_:
            out_.append(f"{nm_} не загружается" + (f" (WinError {wc_.group(1)})" if wc_ else ""))
    return "; ".join(out_) + zs_


def zluda_plans(log):
    if not zluda_applicable():
        return []
    h_ = hip_sdk_find()
    if not h_:
        if not _ZL_SAID.get("nohip"):
            _ZL_SAID["nohip"] = 1
            log("  ! " + hip_sdk_hint() + " (пока — дальше без ZLUDA)")
        return []
    if h_["gfx"] is False and not _ZL_SAID.get("nogfx"):
        _ZL_SAID["nogfx"] = 1
        log(f"  ! в AMD HIP SDK {h_['ver']} нет ядер rocBLAS для этой видеокарты — ZLUDA попробуется, но может не "
            f"посчитать")
    return [(ZLUDA_PLAN_NAME, [f"torch=={ZLUDA_TORCH}"], ZLUDA_INDEX)]


def zluda_prepare(R, log, progress=lambda f, t="": None):
    if _zluda_complete(ZLUDA_DIR):
        return ZLUDA_DIR
    try:
        return zluda_download(lambda f: progress(0.15, "скачиваю ZLUDA"), log)
    except Cancelled:
        raise
    except Exception as ex:
        u_ = zluda_user_dirs()
        if u_:
            log(f"  ZLUDA не скачалась ({ex}) — беру уже стоящую: {u_[0]}")
            return u_[0]
        log(f"  ! ZLUDA не скачалась: {ex}")
        return None


def zluda_try(R, log, py, probe, skip=None):
    h_ = hip_sdk_find()
    tried_ = set()
    for k_ in range(3):
        zd_ = zluda_dir()
        if not zd_ or not zluda_torch_patch(log, zd_):
            break
        key_ = _vers_load().get("zluda_tag") or zd_
        tried_.add(key_)
        if skip and skip[0] == key_:
            why_ = skip[1] or "PyTorch не загрузился"
            skip = None
        else:
            ti, why_ = _zluda_probe(log, probe)
            if ti:
                for t_ in tried_:
                    if t_ != key_ and not re.search(r"[\\/]", t_):
                        _zluda_mark_bad(t_)
                return ti
        v_ = (_vers_load().get("zluda") or "") if zd_ == ZLUDA_DIR else ""
        log(f"  ! ZLUDA{' ' + v_ if v_ else ''} не посчитала на видеокарте ({why_})")
        if zd_ != ZLUDA_DIR:
            break
        nxt_ = [b_ for b_ in zluda_builds(h_["major"] if h_ else None) if b_[3] not in tried_]
        if not nxt_:
            log("  других сборок ZLUDA для проверки нет")
            break
        log(f"  пробую ZLUDA {nxt_[0][0]}" + (" (проверенная)" if nxt_[0][3] == ZLUDA_PIN_TAG else ""))
        try:
            zluda_download(lambda f: None, log, nxt_[0])
        except Cancelled:
            raise
        except Exception as ex:
            log(f"  ! ZLUDA {nxt_[0][0]} не скачалась: {ex}")
            break
    zluda_env(on=False)
    return None


def _zluda_probe(log, probe):
    if not _ZL_SAID.get("warm"):
        _ZL_SAID["warm"] = 1
        log("  Первый запуск через ZLUDA: ядра для видеокарты собираются один раз (до 10–20 минут), дальше — "
            "из кэша")
    st_ = "gpu" if "stft" in str(globals().get("_TORCH_CHECK", "")) else "cpu"
    zluda_env(on=True, stft=st_)
    zluda_report(log)
    ti = probe()
    if st_ == "gpu" and ti and not ti[1] and "только stft/istft" in ti[2]:
        log("  ZLUDA: stft/istft на видеокарте считают неверно — они пойдут на процессоре (остальное — на карте)")
        st_ = "cpu"
        zluda_env(on=True, stft=st_)
        ti = probe()
    if ti and ti[1]:
        _ZL_SAID["stft"] = st_
        return ti, ""
    return None, (ti[2] if ti else (_TI_ERR.get("t") or "PyTorch не загрузился"))


ZLUDA_HOOK_SRC = r'''# -*- coding: utf-8 -*-
"""AtmosDub 1.51.101: PyTorch через ZLUDA (видеокарты AMD в Windows). Работает, только если задана ATMOSDUB_ZLUDA
(папка ZLUDA); файл пишет программа (zluda.py, ZLUDA_HOOK_SRC) — правки здесь затрутся."""
import os
import sys


def _err(t):
    try:
        sys.stderr.write("ATMOSDUB_ZLUDA_ERR " + t + "\n")
    except Exception:
        pass


def _patch(torch):
    """После import torch: cuDNN и ядра внимания flash / mem-efficient / cuDNN выключены и не включаются (MSST
    включает их через sdpa_kernel) — внимание считается обычным путём (math); stft/istft — на процессоре, если
    программа не проверила их на видеокарте (ATMOSDUB_ZLUDA_STFT=gpu)."""
    try:
        torch.backends.cudnn.enabled = False
    except Exception:
        pass
    try:
        import torch.backends.cuda as bc
        for n, v in (("enable_flash_sdp", False), ("enable_mem_efficient_sdp", False), ("enable_cudnn_sdp", False),
                     ("enable_math_sdp", True)):
            f = getattr(bc, n, None)
            if f is not None:
                f(v)
        nothing = lambda *a, **k: None
        mods = [bc]
        try:
            import torch.nn.attention as na
            mods.append(na)
        except Exception:
            pass
        for m in mods:
            for n in ("enable_flash_sdp", "enable_mem_efficient_sdp", "enable_cudnn_sdp", "enable_math_sdp"):
                if hasattr(m, n):
                    setattr(m, n, nothing)
    except Exception as e:
        _err("sdp: %s" % e)
    torch._atmosdub_stft, torch._atmosdub_istft = torch.stft, torch.istft
    if os.environ.get("ATMOSDUB_ZLUDA_STFT") == "gpu":
        return

    def on_cpu(f):
        def g(input, *a, **k):
            if torch.is_tensor(input) and input.is_cuda:
                dev = input.device
                a = [x.cpu() if torch.is_tensor(x) else x for x in a]
                k = {n: (v.cpu() if torch.is_tensor(v) else v) for n, v in k.items()}
                return f(input.cpu(), *a, **k).to(dev)
            return f(input, *a, **k)
        return g
    torch.stft, torch.istft = on_cpu(torch.stft), on_cpu(torch.istft)
    torch.Tensor.stft, torch.Tensor.istft = on_cpu(torch.Tensor.stft), on_cpu(torch.Tensor.istft)


class _TorchHook:
    """Ждёт import torch (сам torch не грузит: этот Python запускают и для мелочей) и правит его после загрузки."""

    def find_spec(self, name, path=None, target=None):
        if name != "torch":
            return None
        try:
            sys.meta_path.remove(self)
        except ValueError:
            pass
        import importlib.util
        spec = importlib.util.find_spec("torch")
        if spec is None or spec.loader is None or not hasattr(spec.loader, "exec_module"):
            return spec
        orig = spec.loader.exec_module

        def exec_module(module):
            orig(module)
            _patch(module)
        spec.loader.exec_module = exec_module
        return spec


_DLL_DIRS = []      # os.add_dll_directory: ссылки держатся, пока жив процесс


def _load(p):
    """Библиотека по полному пути (её зависимости ищутся и рядом с ней); ошибка — строкой в stderr."""
    import ctypes
    try:
        ctypes.WinDLL(p)
        return True
    except OSError as e:
        _err("%s: %s" % (os.path.basename(p), e))
        return False


def _init():
    zd = os.environ.get("ATMOSDUB_ZLUDA")
    if os.name != "nt" or not zd or not os.path.isdir(zd):
        return
    hb = os.environ.get("ATMOSDUB_HIP_BIN", "")
    if not (hb and os.path.isdir(hb)):
        _err("нет папки bin AMD HIP SDK (%s) — библиотеки ZLUDA не загрузятся" % (hb or "не задана"))
        hb = ""
    # 1.51.101 (18.12): как SD.Next (modules/zluda_installer.py, load()): папки HIP SDK и ZLUDA — в поиск библиотек
    # (PATH — для запасной попытки PyTorch через LoadLibraryW; add_dll_directory — для LOAD_LIBRARY_SEARCH_DEFAULT_DIRS,
    # с которым PyTorch грузит torch\lib), затем всё нужное — заранее и по полному пути: nvcuda.dll и nvml.dll ZLUDA,
    # библиотеки HIP SDK, библиотеки ZLUDA в torch\lib. Зависимость, уже загруженная по имени, Windows больше не ищет
    for d in (hb, zd):
        if d:
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            try:
                _DLL_DIRS.append(os.add_dll_directory(d))
            except Exception:
                pass
    os.environ.setdefault("ZLUDA_COMGR_LOG_LEVEL", "1")
    os.environ.setdefault("DISABLE_ADDMM_CUDA_LT", "1")       # cublasLt у ZLUDA без hipBLASLt (RX 6000) нет
    lib = os.path.join(os.path.dirname(os.path.abspath(__file__)), "torch", "lib")
    nv = os.path.join(lib, "nvrtc_cuda.dll")
    if os.path.isfile(nv):
        os.environ.setdefault("ZLUDA_NVRTC_LIB", nv)
    # nvcuda.dll ZLUDA — раньше всех: PyTorch (cudart) ищет nvcuda.dll по имени и получит уже загруженную
    for n in ("nvcuda.dll", "nvml.dll"):
        p = os.path.join(zd, n)
        if os.path.isfile(p):
            _load(p)
    if hb:
        # torch грузит свои DLL с LOAD_LIBRARY_SEARCH_DEFAULT_DIRS (PATH не смотрится) — библиотеки HIP SDK заранее
        for n in ("rocblas.dll", "rocsolver.dll", "rocsparse.dll", "hipsparse.dll", "hipfft.dll", "rocfft.dll"):
            p = os.path.join(hb, n)
            if os.path.isfile(p):
                _load(p)
        # библиотеки ZLUDA под именами CUDA 11 (zluda_torch_patch) — тоже заранее: не загрузится — в stderr её имя
        # и причина (программа покажет это в журнале). Библиотеки NVIDIA (десятки МБ) не трогаются
        for n in ("cublas64_11.dll", "cusparse64_11.dll", "cufft64_10.dll", "cufftw64_10.dll", "nvrtc64_112_0.dll"):
            p = os.path.join(lib, n)
            try:
                small = os.path.getsize(p) < 16 * 2 ** 20
            except OSError:
                small = False
            if small:
                _load(p)
    if "torch" in sys.modules:
        _patch(sys.modules["torch"])
    else:
        sys.meta_path.insert(0, _TorchHook())


try:
    _init()
except Exception as _e:
    _err(str(_e))
'''
