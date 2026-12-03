"""GPU layer: Qwen2.5 (LLM), Facebook NLLB-200 (translation, the only translator) and a sentence embedder (RAG), all loaded on the GPU at startup in a background thread.
status() powers the GPU panel in the app so you can see what is on which device. Everything degrades loudly (never silently) when CUDA or a model is missing."""
import os, re, json, time, threading, sqlite3, hashlib
from config import DB_PATH, NLLB_MODEL, MODEL_NAME, HF_TOKEN
try: from lang_pack import EXTRA_LANGS, extra_detect
except Exception: EXTRA_LANGS, extra_detect = {}, (lambda t: None)

NLLB_LANGS = {"English": "eng_Latn", "Hindi (हिंदी)": "hin_Deva", "Tamil (தமிழ்)": "tam_Taml", "Telugu (తెలుగు)": "tel_Telu", "Kannada (ಕನ್ನಡ)": "kan_Knda", "Malayalam (മലയാളം)": "mal_Mlym",
    "Marathi (मराठी)": "mar_Deva", "Bengali (বাংলা)": "ben_Beng", "Gujarati (ગુજરાતી)": "guj_Gujr", "Punjabi (ਪੰਜਾਬੀ)": "pan_Guru", "Odia (ଓଡ଼ିଆ)": "ory_Orya", "Assamese (অসমীয়া)": "asm_Beng",
    "Urdu (اردو)": "urd_Arab", "Sanskrit (संस्कृतम्)": "san_Deva", "Nepali (नेपाली)": "npi_Deva", "Sindhi (سنڌي)": "snd_Arab", "Sinhala (සිංහල)": "sin_Sinh", "French (Français)": "fra_Latn",
    "German (Deutsch)": "deu_Latn", "Spanish (Español)": "spa_Latn", "Chinese (中文)": "zho_Hans", "Japanese (日本語)": "jpn_Jpan", "Arabic (العربية)": "arb_Arab"}
NLLB_LANGS.update(EXTRA_LANGS)

S = {"cuda": False, "gpu": None, "vram_gb": 0, "torch": None, "started": None,
     "models": {"llm": {"name": None, "state": "pending", "device": None, "sec": None, "err": None}, "nllb": {"name": NLLB_MODEL, "state": "pending", "device": None, "sec": None, "err": None},
                "embed": {"name": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "state": "pending", "device": None, "sec": None, "err": None},
                "rerank": {"name": "cross-encoder/ms-marco-MiniLM-L-6-v2", "state": "pending", "device": None, "sec": None, "err": None}},
     "stats": {"tok_s": None, "translate_ms": None, "translations": 0, "llm_calls": 0}}
_M = {"llm": None, "tok": None, "nllb": None, "nllb_tok": None, "embed": None, "rerank": None}
_LOCK = threading.Lock(); _GEN = threading.Lock()

def _cache_db():
    c = sqlite3.connect(DB_PATH, timeout=30); c.execute("PRAGMA journal_mode=WAL;"); c.execute("CREATE TABLE IF NOT EXISTS tr_cache(k TEXT PRIMARY KEY, v TEXT)"); return c
_TC = {}

def _probe():
    try:
        import torch
        S["torch"] = torch.__version__; S["cuda"] = bool(torch.cuda.is_available())
        if S["cuda"]: p = torch.cuda.get_device_properties(0); S["gpu"] = p.name; S["vram_gb"] = round(p.total_memory / 2**30, 1)
    except Exception as e: S["torch"] = f"unavailable: {e}"

def vram_used():
    try:
        import torch
        if S["cuda"]: return round(torch.cuda.memory_allocated() / 2**30, 2), round(torch.cuda.memory_reserved() / 2**30, 2)
    except Exception: pass
    return 0, 0

def status():
    u, r = vram_used(); return {**{k: S[k] for k in ("cuda", "gpu", "vram_gb", "torch")}, "vram_used_gb": u, "vram_reserved_gb": r, "models": S["models"], "stats": S["stats"], "mode": S.get("mode", configured_mode()), "requested_mode": os.getenv("AI_MODE","AUTO"), "mode_note": S.get("mode_note"), "uptime_s": round(time.time() - (S["started"] or time.time()))}

def _load_nllb():
    m = S["models"]["nllb"]; t = time.time()
    import torch
    try:
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        m.update(state="downloading", err=None)
        path = _download(NLLB_MODEL, m)
        tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
        from pathlib import Path
        if not (Path(path) / "model.safetensors").exists() and not (Path(path) / "model.safetensors.index.json").exists():
            from packaging.version import Version
            if Version(torch.__version__.split("+")[0]) < Version("2.6"):
                raise RuntimeError("NLLB .bin weights require PyTorch >= 2.6; use a current Colab runtime.")
        failures = []
        variants=[]
        if S["cuda"]:
            variants.append(("cuda","NF4" if S.get("mode")=="LITE" else "float16"))
            if S.get("mode")=="FULL":variants.append(("cuda","float32"))
        if S.get("mode")!="LITE" or not S["cuda"] or _flag("ALLOW_CPU_TRANSLATION_FALLBACK",False):variants.append(("cpu","float32"))
        for dev,precision in variants:
            mdl = None
            try:
                m.update(state="loading", device=dev)
                # FP32 + eager attention avoids mixed Half/Float operations in NLLB.
                if precision=="NF4":
                    from transformers import BitsAndBytesConfig
                    mdl=AutoModelForSeq2SeqLM.from_pretrained(path,quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=torch.float16),device_map={"":0},torch_dtype=torch.float16,attn_implementation="eager",local_files_only=True).eval()
                else:
                    dtype=torch.float16 if precision=="float16" else torch.float32
                    mdl=AutoModelForSeq2SeqLM.from_pretrained(path,torch_dtype=dtype,attn_implementation="eager",local_files_only=True).to(dev).eval()
                _M["nllb"], _M["nllb_tok"] = mdl, tok
                m.update(state="warming")
                with _GEN:
                    ml = _gen_batch(["Hello. How are you?"], "eng_Latn", "mal_Mlym", bs=1, beams=2)[0]
                    en = _gen_batch(["സുഖമാണോ?"], "mal_Mlym", "eng_Latn", bs=1, beams=2)[0]
                if not ml or not _script_ok(ml, "mal_Mlym") or not en or not re.search(r"[A-Za-z]{2}", en):
                    raise RuntimeError("NLLB bidirectional Malayalam smoke test failed")
                m.update(state="ready", device=dev, sec=round(time.time()-t,1), err=None, quant=precision, self_test="English / Malayalam both directions passed")
                return
            except Exception as exc:
                failures.append(f"{dev}: {str(exc)[:300]}"); m.update(err=str(exc)[:300], fallback_history=failures[:]); print("NLLB device failed:", dev, type(exc).__name__, str(exc)[:200], flush=True)
                _M["nllb"] = _M["nllb_tok"] = None
            del mdl
            if S["cuda"]: torch.cuda.empty_cache()
        raise RuntimeError(m.get("err") or "NLLB failed on all devices")
    except Exception as e: m.update(state="failed", err=str(e)[:300])

def _load_embed():
    m = S["models"]["embed"]; t = time.time()
    try:
        from sentence_transformers import SentenceTransformer
        m["state"] = "loading"; dev = "cuda" if S["cuda"] else "cpu"; _M["embed"] = SentenceTransformer(m["name"], device=dev); m.update(state="ready", device=dev, sec=round(time.time() - t, 1), err=None)
        try:
            import rag; rag.warm()
        except Exception: pass
    except Exception as e: m.update(state="failed", err=str(e)[:300])

def _load_rerank():
    m = S["models"]["rerank"]; t = time.time()
    try:
        from sentence_transformers import CrossEncoder
        m["state"] = "loading"; dev = "cuda" if S["cuda"] else "cpu"; _M["rerank"] = CrossEncoder(m["name"], device=dev, max_length=384); m.update(state="ready", device=dev, sec=round(time.time() - t, 1), err=None)
    except Exception as e: m.update(state="failed", err=str(e)[:300])
def rerank(q, passages):
    """Cross-encoder relevance scores (higher = better) or None when the reranker is not loaded."""
    import numpy as np
    if _M["rerank"] is None or not passages: return None
    return np.asarray(_M["rerank"].predict([(q, p) for p in passages], batch_size=32, show_progress_bar=False), dtype="float32")

def _verify_weights(path):
    """Reject missing or incomplete weight sets before calling Transformers."""
    from pathlib import Path
    p = Path(path)
    def present(f):
        return f.is_file() and f.stat().st_size > 0
    for name in ("model.safetensors", "pytorch_model.bin"):
        if present(p / name): return
    for name in ("model.safetensors.index.json", "pytorch_model.bin.index.json"):
        ix = p / name
        if present(ix):
            files = set(json.loads(ix.read_text()).get("weight_map", {}).values())
            if files and all(present(p / f) for f in files): return
    raise RuntimeError("Model snapshot has no complete weight set: " + str(p))

def _download(name, m):
    """Resume standard Hub cache downloads, show actual blob bytes, retry transient failures."""
    from huggingface_hub import snapshot_download, HfApi, constants
    pats = ["*.json", "*.safetensors", "*.txt", "*.model", "tokenizer*", "pytorch_model.bin", "pytorch_model-*.bin"]
    root = os.path.join(constants.HF_HUB_CACHE, "models--" + name.replace("/", "--"), "blobs")
    stop = threading.Event()
    m.update(state="downloading", done_gb=0, total_gb=None, last_progress_s=0)
    def poll():
        last = -1; changed = time.monotonic()
        while not stop.is_set():
            try:
                size = sum(os.path.getsize(os.path.join(root,f)) for f in os.listdir(root) if os.path.isfile(os.path.join(root,f))) if os.path.isdir(root) else 0
                if size != last: last = size; changed = time.monotonic()
                m.update(done_gb=round(size/2**30,2), last_progress_s=round(time.monotonic()-changed))
            except OSError: pass
            stop.wait(2)
    threading.Thread(target=poll, daemon=True).start()
    try:
        try:
            info = HfApi().model_info(name, files_metadata=True, token=HF_TOKEN or None, timeout=20)
            if any(x.rfilename.endswith(".safetensors") for x in info.siblings):pats=[p for p in pats if not p.endswith(".bin")]
            from fnmatch import fnmatch
            m["total_gb"] = round(sum((x.size or 0) for x in info.siblings if any(fnmatch(x.rfilename,p) for p in pats)) / 2**30,2)
        except Exception: pass
        for attempt in range(1,4):
            m.update(attempt=attempt, err=None)
            try:
                print(f"Downloading {name}: attempt {attempt}/3 (resumes cache)", flush=True)
                path = snapshot_download(name, allow_patterns=pats, token=HF_TOKEN or None, max_workers=2, etag_timeout=15)
                _verify_weights(path)
                return path
            except Exception as exc:
                m.update(err=f"Download attempt {attempt}: {str(exc)[:180]}")
                print(m["err"], flush=True)
                if attempt == 3: raise
                time.sleep(3*attempt)
    finally: stop.set()

def _load_cuda_llm():
    m = S["models"]["llm"]; t = time.time()
    try:
        import torch; from transformers import AutoTokenizer, AutoModelForCausalLM
        if not S["cuda"]: raise RuntimeError("No CUDA GPU; SQL, taught answers and RAG remain available.")
        vram = S["vram_gb"]
        ladder = [MODEL_NAME] if MODEL_NAME else (["Qwen/Qwen2.5-7B-Instruct", "Qwen/Qwen2.5-3B-Instruct", "Qwen/Qwen2.5-1.5B-Instruct"] if vram >= 22 else ["Qwen/Qwen2.5-3B-Instruct", "Qwen/Qwen2.5-1.5B-Instruct"] if vram >= 8 else ["Qwen/Qwen2.5-1.5B-Instruct", "Qwen/Qwen2.5-0.5B-Instruct"])
        dt = torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
        failures = []
        for name in ladder:
            mdl = None
            try:
                m.update(state="downloading", name=name, err=None, fallback_history=failures[:]); path = _download(name,m)
                m.update(state="loading"); tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
                mdl = AutoModelForCausalLM.from_pretrained(path, torch_dtype=dt, attn_implementation="eager", device_map={"":0}, low_cpu_mem_usage=True, local_files_only=True).eval()
                m.update(state="warming")
                # Readiness tests execution, not whether a small model knows a specific fact.
                # Keep a separate factual-quality warning instead of discarding working weights.
                answer = ""; factual = False
                for prompt in ("What is the capital of France? Answer briefly.", "Say hello in one short sentence."):
                    pr = tok.apply_chat_template([{"role":"user","content":prompt}], tokenize=False, add_generation_prompt=True)
                    e = tok(pr, return_tensors="pt").to("cuda:0")
                    with _GEN, torch.inference_mode():
                        o = mdl.generate(**e, max_new_tokens=48, min_new_tokens=1, do_sample=False, pad_token_id=tok.eos_token_id)
                    answer = tok.decode(o[0][e["input_ids"].shape[1]:], skip_special_tokens=True).strip()
                    if answer and any(ch.isalnum() for ch in answer):
                        factual = "paris" in answer.lower() if prompt.startswith("What") else False
                        break
                if not answer or not any(ch.isalnum() for ch in answer):
                    raise RuntimeError("LLM generated no readable text in two warm-up attempts")
                _M["llm"], _M["tok"] = mdl,tok
                m.update(state="ready", device="cuda:0", sec=round(time.time()-t,1), err=None, quant=str(dt).replace("torch.",""), self_test="readable generation passed", quality_warning=None if factual else "Factual warm-up not confirmed; evaluate answer quality separately")
                # Draft decoding is optional; avoid extra downloads and VRAM spikes by default.
                if os.getenv("MIRA_DRAFT", "0") == "1": threading.Thread(target=_load_draft,args=(name,path,tok,dt),daemon=True).start()
                return
            except Exception as exc:
                failures.append(f"{name}: {str(exc)[:200]}"); print("LLM fallback:", failures[-1], flush=True)
                _M["llm"] = _M["tok"] = None; m.update(err=failures[-1],fallback_history=failures[:])
            del mdl
            torch.cuda.empty_cache()
        raise RuntimeError(failures[-1] if failures else "No model loaded")
    except Exception as e: m.update(state="failed", err=str(e)[:300])

def _load_draft(name, path, tok, dt):
    """Speculative decoding: a 0.5B Qwen drafts tokens and the main model checks them in one pass. Kept only when it measures faster (>= 1.15x) and gives sane text."""
    import torch
    D = S.setdefault("draft", {"state": "off", "name": None, "speedup": None, "err": None})
    try:
        if not ("Qwen2.5-3B" in name and S["vram_gb"] >= 8): D.update(state="off", err="only used with the 3B model"); return
        from transformers import AutoModelForCausalLM
        dn = "Qwen/Qwen2.5-0.5B-Instruct"; D.update(state="loading", name=dn); dp = _download(dn, {})
        dm = AutoModelForCausalLM.from_pretrained(dp, torch_dtype=dt, device_map={"": 0}, low_cpu_mem_usage=True).eval(); mdl = _M["llm"]
        pr = tok.apply_chat_template([{"role": "user", "content": "List three tips for keeping stock levels healthy in a retail outlet."}], tokenize=False, add_generation_prompt=True); e = tok(pr, return_tensors="pt").to("cuda:0")
        def run(**kw):
            torch.cuda.synchronize(); t0 = time.time()
            with _GEN, torch.inference_mode(): o = mdl.generate(**e, max_new_tokens=48, do_sample=False, pad_token_id=tok.eos_token_id, **kw)
            torch.cuda.synchronize(); return time.time() - t0, tok.decode(o[0][e["input_ids"].shape[1]:], skip_special_tokens=True)
        run(); run(assistant_model=dm)                                   # warm both paths
        t1, a1 = run(); t2, a2 = run(assistant_model=dm); sp = t1 / max(t2, 1e-3)
        if sp >= 1.15 and len(a2.strip()) > 20 and a2.strip()[:30] == a1.strip()[:30]: _M["draft"] = dm; D.update(state="ready", speedup=round(sp, 2), err=None)
        else: del dm; torch.cuda.empty_cache(); D.update(state="off", speedup=round(sp, 2), err="not faster on this GPU, so it is not used")
    except Exception as ex: _M["draft"] = None; D.update(state="off", err=str(ex)[:200])
def configured_mode():
    mode=os.getenv("AI_MODE","AUTO").strip().upper()
    if mode not in ("AUTO","FULL","LITE","OFF"): raise ValueError("AI_MODE must be AUTO, FULL, LITE or OFF")
    if mode=="AUTO":
        from hardware_mode import choose
        return choose(S["vram_gb"] if S["cuda"] else 0)
    return mode

def _off(key, reason):
    S["models"][key].update(state="off",device=None,err=reason)

def _flag(name, default):
    value=os.getenv(name,"auto").strip().lower();return default if value in ("", "auto") else value in ("1","true","yes","on")

def _load_gguf():
    m=S["models"]["llm"];t=time.time()
    from huggingface_hub import hf_hub_download
    from llama_cpp import Llama
    name=os.getenv("GGUF_REPO","Qwen/Qwen2.5-3B-Instruct-GGUF");filename=os.getenv("GGUF_FILE","qwen2.5-3b-instruct-q4_k_m.gguf")
    m.update(name=name,state="downloading",device="cpu",err=None,backend="llama.cpp")
    path=hf_hub_download(repo_id=name,filename=filename,token=HF_TOKEN or None,etag_timeout=30)
    m.update(state="loading")
    mdl=Llama(model_path=path,n_gpu_layers=0,n_ctx=4096,n_batch=128,n_threads=max(1,min(int(os.getenv("CPU_THREADS","4")),os.cpu_count() or 1)),chat_format="chatml",verbose=False)
    m.update(state="warming")
    with _GEN:r=mdl.create_chat_completion(messages=[{"role":"user","content":"Say hello briefly."}],max_tokens=24,temperature=0)
    if not (r["choices"][0]["message"].get("content") or "").strip():raise RuntimeError("GGUF warm-up returned no text")
    _M["llm"]=mdl;_M["tok"]=None;m.update(state="ready",device="cpu",sec=round(time.time()-t,1),err=None,quant="Q4_K_M",backend="llama.cpp",self_test="Readable generation passed; evaluate factual accuracy separately")

def _load_lite_llm():
    m=S["models"]["llm"];t=time.time()
    try:
        import torch
        from transformers import AutoTokenizer, AutoModelForCausalLM
        cuda=S["cuda"]
        if not cuda and os.getenv("CPU_BACKEND","gguf").lower()=="gguf":
            return _load_gguf()
        dev="cuda:0" if cuda else "cpu"
        name=os.getenv("LITE_LLM_MODEL") or ("Qwen/Qwen2.5-3B-Instruct" if cuda else "Qwen/Qwen2.5-0.5B-Instruct")
        m.update(name=name,state="downloading",device=dev,err=None)
        path=_download(name,m);m.update(state="loading")
        tok=AutoTokenizer.from_pretrained(path,local_files_only=True)
        options=dict(local_files_only=True,low_cpu_mem_usage=True,attn_implementation="eager")
        if cuda:
            from transformers import BitsAndBytesConfig
            dtype=torch.bfloat16 if torch.cuda.get_device_capability(0)[0]>=8 else torch.float16
            options.update(torch_dtype=dtype,device_map={"":0},quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=dtype,bnb_4bit_use_double_quant=True));precision="NF4"
            mdl=AutoModelForCausalLM.from_pretrained(path,**options).eval()
        else:
            # M3 CPU fallback. Small FP32 model, not a claim of GGUF quantization.
            threads=max(1,min(int(os.getenv("CPU_THREADS","4")),os.cpu_count() or 1));torch.set_num_threads(threads)
            mdl=AutoModelForCausalLM.from_pretrained(path,torch_dtype=torch.float32,**options).to(dev).eval();precision="float32"
        m.update(state="warming")
        pr=tok.apply_chat_template([{"role":"user","content":"Say hello in one short sentence."}],tokenize=False,add_generation_prompt=True)
        e=tok(pr,return_tensors="pt").to(dev)
        with _GEN,torch.inference_mode():o=mdl.generate(**e,max_new_tokens=24,min_new_tokens=1,do_sample=False,pad_token_id=tok.eos_token_id)
        answer=tok.decode(o[0][e["input_ids"].shape[1]:],skip_special_tokens=True).strip()
        if not any(ch.isalnum() for ch in answer):raise RuntimeError("No readable warm-up output")
        _M["llm"],_M["tok"]=mdl,tok;m.update(state="ready",device=dev,sec=round(time.time()-t,1),err=None,quant=precision,self_test="Readable generation passed; evaluate factual accuracy separately")
    except Exception as e:
        _M["llm"]=_M["tok"]=None;m.update(state="failed",err=str(e)[:300]);print("LITE LLM failed:",type(e).__name__,str(e)[:200],flush=True)

def _load_llm():
    mode=S.get("mode") or configured_mode()
    if mode=="OFF":_off("llm","Disabled by OFF mode");return
    if mode=="FULL":
        if not S["cuda"] or S["vram_gb"]<12:
            S["models"]["llm"].update(state="failed",err="FULL requires a CUDA GPU with at least 12 GB VRAM; select LITE or OFF")
            return
        return _load_cuda_llm()
    return _load_lite_llm()

def start():
    """Load optional models serially to limit peak memory; app remains usable meanwhile."""
    if S["started"]:return
    S["started"]=time.time();_probe();S["mode"]=mode=configured_mode()
    if mode=="OFF":
        for k in S["models"]:_off(k,"Disabled by OFF mode")
        return
    if mode=="FULL" and (not S["cuda"] or S["vram_gb"]<12):
        from hardware_mode import choose
        S["mode"]=mode=choose(S["vram_gb"] if S["cuda"] else 0)
        S["mode_note"]="FULL unavailable; selected "+mode
        if mode=="OFF":
            for k in S["models"]:_off(k,S["mode_note"])
            return
    use_nllb=_flag("ENABLE_NLLB",mode=="FULL" or (mode=="LITE" and S["cuda"] and S["vram_gb"]>=6))
    use_embed=_flag("ENABLE_EMBED",mode=="FULL")
    use_rerank=_flag("ENABLE_RERANK",mode=="FULL")
    for key,enabled in (("nllb",use_nllb),("embed",use_embed),("rerank",use_rerank)):
        if not enabled:_off(key,"Optional model disabled in this configuration")
    def load():
        _load_llm()
        if not llm_ready() and S.get("mode")=="FULL":
            S["mode_note"]="FULL LLM failed; trying LITE";S["mode"]="LITE";_load_llm()
        if not llm_ready():
            S["mode_note"]="Language model unavailable; SQL, lexical RAG and taught answers remain active."
        if use_nllb:_load_nllb()
        if use_embed:_load_embed()
        if use_rerank:_load_rerank()
    threading.Thread(target=load,daemon=True).start()

# ---------------------------------------------------------------- translation (NLLB-200 only)
def code_of(lang): return lang if lang in NLLB_LANGS.values() else NLLB_LANGS.get(lang, "eng_Latn")
def detect(text):
    if not text: return "eng_Latn"
    ex = extra_detect(text)
    if ex: return ex
    for ch in text:
        for lo, hi, c in (("஀", "௿", "tam_Taml"), ("ऀ", "ॿ", "hin_Deva"), ("ఀ", "౿", "tel_Telu"), ("ಀ", "೿", "kan_Knda"), ("ഀ", "ൿ", "mal_Mlym"), ("ঀ", "৿", "ben_Beng"), ("઀", "૿", "guj_Gujr"), ("਀", "੿", "pan_Guru"), ("଀", "୿", "ory_Orya"), ("؀", "ۿ", "arb_Arab")):
            if lo <= ch <= hi: return c
    return "eng_Latn"
def _split(text, limit=300):
    parts = re.split(r"(?<=[.!?।。؟])\s+", str(text).strip()); out, cur = [], ""
    for x in parts:
        if cur and len(cur) + len(x) + 1 > limit: out.append(cur); cur = x
        else: cur = (cur + " " + x).strip()
    if cur: out.append(cur)
    return out or [str(text)[:limit]]
def _tid(tok, code):
    try:
        i = tok.convert_tokens_to_ids(code)
        if i is not None and i != tok.unk_token_id: return i
    except Exception: pass
    try: return tok.lang_code_to_id[code]
    except Exception: return None
def _gen_batch(segs, src, tgt, bs=8, beams=2):
    import torch
    mdl, tok = _M["nllb"], _M["nllb_tok"]; tok.src_lang = src; fid = _tid(tok, tgt); out = [None] * len(segs); order = sorted(range(len(segs)), key=lambda i: len(segs[i]))
    for b in range(0, len(order), bs):
        idx = order[b:b + bs]; enc = tok([segs[i] for i in idx], return_tensors="pt", padding=True, truncation=True, max_length=200).to(mdl.device)
        with torch.inference_mode(), torch.autocast(device_type=mdl.device.type, enabled=False):
            g = mdl.generate(**enc, forced_bos_token_id=fid, max_new_tokens=int(min(256, enc["input_ids"].shape[1] * 1.5 + 12)), num_beams=beams, do_sample=False,
                             no_repeat_ngram_size=4, repetition_penalty=1.12, early_stopping=(beams > 1))
        for i, o in zip(idx, tok.batch_decode(g, skip_special_tokens=True)): out[i] = o.strip()
    return out
def ready(): return S["models"]["nllb"]["state"] == "ready" and _M["nllb"] is not None

# ---- protected tokens: ids, numbers, units, money, urls and code are never sent through the model (it garbles them) and are put back afterwards
_PROT = re.compile(r"`[^`]+`|https?://\S+|[\w.+-]+@[\w-]+\.[\w.]+|\b[A-Z]{2,6}-[A-Z]?\d{2,}\b|#\d+|[$€£₹]\s?\d[\d,]*(?:\.\d+)?[kKmM]?|\d[\d,]*(?:\.\d+)?\s?(?:%|nm|NM|kn|kg|km/h|km|TEU|USD|INR|mm|h|d)?(?![\w])")
_TOK = "Q{}Z"
def _protect(t):
    keep = []
    def rep(m): keep.append(m.group(0)); return _TOK.format(len(keep) - 1)
    return _PROT.sub(rep, t), keep
def _restore(t, keep):
    ok = True
    for i, v in enumerate(keep):
        tk = _TOK.format(i)
        if tk not in t:
            m = re.search(r"Q\s?" + str(i) + r"\s?Z", t)
            if m: t = t[:m.start()] + tk + t[m.end():]
            else: ok = False
        t = t.replace(tk, v.strip("`") if v.startswith("`") else v)
    return t, ok
def _loops(o, src):
    """True when the output looks like a hallucination: far longer than the source, or a repeating phrase."""
    if len(o) > 3.2 * len(src) + 30: return True
    w = o.split()
    return len(w) > 8 and len(set(w)) < len(w) * 0.35
def _script_ok(o, code):
    blocks = {"hin_Deva": ("ऀ", "ॿ"), "tam_Taml": ("஀", "௿"), "tel_Telu": ("ఀ", "౿"), "kan_Knda": ("ಀ", "೿"), "mal_Mlym": ("ഀ", "ൿ"), "ben_Beng": ("ঀ", "৿"), "guj_Gujr": ("઀", "૿"), "pan_Guru": ("਀", "੿"), "arb_Arab": ("؀", "ۿ"), "urd_Arab": ("؀", "ۿ"), "rus_Cyrl": ("Ѐ", "ӿ"), "ell_Grek": ("Ͱ", "Ͽ"), "heb_Hebr": ("֐", "׿"), "tha_Thai": ("฀", "๿"), "kor_Hang": ("가", "힣"), "jpn_Jpan": ("぀", "ヿ"), "zho_Hans": ("一", "鿿"), "zho_Hant": ("一", "鿿")}
    r = blocks.get(code)
    if not r: return bool(re.search(r"[A-Za-z]", o)) if code == "eng_Latn" else True
    letters = [ch for ch in o if ch.isalpha()]
    return not letters or sum(1 for ch in letters if r[0] <= ch <= r[1]) / len(letters) > 0.3
_MD = re.compile(r"^(\s*(?:[-*•]\s+|\d+[.)]\s+|#{1,6}\s+|>\s+)?)(.*?)(\s*)$")
def _units(text):
    """Split markdown/plain text into [(prefix, body, suffix, kind)] translation units. Tables are split per cell, bold markers are kept around the unit."""
    units = []
    for line in str(text).split("\n"):
        if not line.strip(): units.append(("", "", "", "blank")); continue
        if line.strip().startswith("|") and line.count("|") >= 2:
            if re.fullmatch(r"[\s|:-]+", line): units.append((line, "", "", "raw")); continue
            cells = line.strip().strip("|").split("|"); units.append(("|", [c.strip() for c in cells], "|", "row")); continue
        m = _MD.match(line); pre, body, suf = m.group(1), m.group(2), m.group(3); wrap = ""
        if body.startswith("**") and body.endswith("**") and body.count("**") == 2: wrap = "**"; body = body[2:-2]
        body = body.replace("**", "")
        units.append((pre + wrap, body, wrap + suf, "line"))
    return units
def _translate_segments(segs, src, tgt):
    """segs: raw English segments. Returns translated, with protected tokens, quality gates and retries."""
    prot = [_protect(x) for x in segs]; out = _gen_batch([p[0] for p in prot], src, tgt); final = [None] * len(segs); retry = []
    for i, ((p, keep), o) in enumerate(zip(prot, out)):
        if not o or _loops(o, p) or not _script_ok(o, tgt): retry.append(i); continue
        r, ok = _restore(o, keep)
        if not ok: retry.append(i); continue
        final[i] = r
    if retry:
        # Retry with protected tokens; never silently return untranslated text as success.
        o2 = _gen_batch([prot[i][0] for i in retry], src, tgt, bs=4, beams=1)
        for i, o in zip(retry, o2):
            restored, ok = _restore(o, prot[i][1]) if o else ("", False)
            if not ok or not restored or _loops(o, prot[i][0]) or not _script_ok(o,tgt):
                raise RuntimeError("Translation quality check failed; original text retained")
            final[i] = restored
    return final
_CV = "v4_fp32"
def translate_many(texts, tgt="eng_Latn", src="eng_Latn"):
    """Batch translate with a persistent cache. Markdown-aware, protects ids/numbers/units, gates the model output. Returns (list, error|None)."""
    src, tgt = code_of(src), code_of(tgt)
    if src == tgt: return list(texts), None
    if not ready(): return list(texts), f"NLLB-200 is {S['models']['nllb']['state']}" + (f": {S['models']['nllb']['err']}" if S["models"]["nllb"]["err"] else "")
    res = [None] * len(texts); need = {}; t0 = time.time()
    for i, tx in enumerate(texts):
        if not tx or not str(tx).strip(): res[i] = tx; continue
        k = hashlib.md5(f"{_CV}|{src}|{tgt}|{tx}".encode()).hexdigest(); hit = _TC.get(k)
        if hit is None:
            try:
                with _LOCK: r = _cache_db().execute("SELECT v FROM tr_cache WHERE k=?", (k,)).fetchone()
                hit = r[0] if r else None
            except Exception: hit = None
        if hit is not None: res[i] = hit; _TC[k] = hit
        else: need.setdefault(k, []).append(i)
    if need:
        keys = list(need); plans = {}; segs = []
        for k in keys:
            units = _units(texts[need[k][0]]); plan = []
            for pre, body, suf, kind in units:
                if kind == "row":
                    ids = []
                    for c in body:
                        ss = [x for x in _split(c)] if any(ch.isalpha() for ch in c) else []
                        ids.append((c, [len(segs) + j for j in range(len(ss))])); segs.extend(ss)
                    plan.append((pre, ids, suf, kind))
                elif kind == "line" and any(ch.isalpha() for ch in body):
                    ss = _split(body); plan.append((pre, (body, [len(segs) + j for j in range(len(ss))]), suf, kind)); segs.extend(ss)
                else: plan.append((pre, body, suf, "keep" if kind != "row" else kind))
            plans[k] = plan
        with _GEN:
            try: outs = _translate_segments(segs, src, tgt) if segs else []
            except Exception as e: return [t if r is None else r for t, r in zip(texts, res)], f"NLLB error: {str(e)[:160]}"
        def cell(c, idx): return " ".join(outs[j] for j in idx) if idx else c
        try:
            cdb = _cache_db()
            for k in keys:
                lines = []
                for pre, body, suf, kind in plans[k]:
                    if kind == "blank": lines.append("")
                    elif kind == "raw": lines.append(pre)
                    elif kind == "row": lines.append("| " + " | ".join(cell(c, idx) for c, idx in body) + " |")
                    elif kind == "line": lines.append(pre + cell(*body) + suf)
                    else: lines.append(pre + (body if isinstance(body, str) else "") + suf)
                v = "\n".join(lines).strip() or texts[need[k][0]]; _TC[k] = v
                for i in need[k]: res[i] = v
                cdb.execute("INSERT OR REPLACE INTO tr_cache VALUES(?,?)", (k, v))
            cdb.commit(); cdb.close()
        except Exception as e:
            return [t if r is None else r for t, r in zip(texts, res)], f"cache error: {str(e)[:120]}"
        S["stats"]["translate_ms"] = round((time.time() - t0) * 1000); S["stats"]["translations"] += len(segs)
    return [t if r is None else r for t, r in zip(texts, res)], None
def translate(text, tgt="eng_Latn", src=None):
    r, e = translate_many([text], tgt, src or detect(text)); return r[0], e

# ---------------------------------------------------------------- LLM
def llm_ready(): return S["models"]["llm"]["state"] == "ready" and _M["llm"] is not None
class _Deg:
    """Stops generation when the model starts looping (the last 24 tokens use 3 or fewer distinct ids)."""
    def __init__(self, n0): self.n0 = n0
    def __call__(self, input_ids, scores, **kw):
        import torch; g = input_ids[0, self.n0:]; bad = g.shape[0] >= 24 and len(set(g[-24:].tolist())) <= 3
        return torch.full((input_ids.shape[0],), bool(bad), dtype=torch.bool, device=input_ids.device)
def llm_stream(messages, max_new_tokens=260, temperature=0.2):
    """Yields text pieces as they are generated on the GPU. Returns immediately (empty) when the model is not loaded."""
    if not llm_ready(): return
    if S["models"]["llm"].get("backend")=="llama.cpp":
        mdl=_M["llm"];messages=list(messages);cap=4096-min(int(max_new_tokens),700)-256
        # Budget the chat context before inference, retaining the newest turn.
        size=lambda:sum(len(mdl.tokenize(str(m["content"]).encode("utf-8"),add_bos=False))+10 for m in messages)
        while len(messages)>2 and size()>cap:del messages[1 if messages[0]["role"]=="system" else 0: (3 if messages[0]["role"]=="system" else 2)]
        if size()>cap:messages[-1]={**messages[-1],"content":messages[-1]["content"][-max(500,cap*2):]}
        start_time=time.monotonic();pieces=[]
        try:
            with _GEN:
                for chunk in mdl.create_chat_completion(messages=messages,max_tokens=min(int(max_new_tokens),700),temperature=max(0,float(temperature)),stream=True):
                    piece=chunk["choices"][0].get("delta",{}).get("content") or ""
                    if piece:pieces.append(piece);yield piece
            S["stats"]["llm_calls"]+=1;S["stats"]["tok_s"]=round(len(mdl.tokenize("".join(pieces).encode("utf-8"),add_bos=False))/max(time.monotonic()-start_time,0.001),1)
        except Exception as exc:S["models"]["llm"]["last_inference_error"]=str(exc)[:300];print("GGUF inference failed:",type(exc).__name__,flush=True)
        return
    import torch; from transformers import TextIteratorStreamer
    tok, mdl = _M["tok"], _M["llm"]
    # Keep the latest user request and system message when limiting context. Drop oldest pairs first.
    messages = list(messages)
    cap = min(5500, max(2048, int(getattr(mdl.config, "max_position_embeddings", 8192)) - int(max_new_tokens) - 64))
    while True:
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        enc = tok(prompt, return_tensors="pt", add_special_tokens=False)
        if enc["input_ids"].shape[1] <= cap or len(messages) <= 2: break
        first = 1 if messages[0].get("role") == "system" else 0
        del messages[first:min(first+2,len(messages)-1)]
    if enc["input_ids"].shape[1] > cap:
        # Preserve recent request rather than silently truncating it from the right.
        enc = {k:v[:,-cap:] for k,v in enc.items()}
    enc = {k:v.to(mdl.device) for k,v in enc.items()}
    st = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True, timeout=120); _dr = _M.get("draft") if temperature <= 0.01 else None; kw = dict(**enc, streamer=st, max_new_tokens=max_new_tokens, do_sample=temperature > 0.01, temperature=max(temperature, 0.01), top_p=.9, repetition_penalty=1.1, pad_token_id=tok.eos_token_id, stopping_criteria=__import__('transformers').StoppingCriteriaList([_Deg(enc['input_ids'].shape[1])]))
    if _dr is not None: kw["assistant_model"] = _dr
    def run():
        try:
            with _GEN, torch.inference_mode(): mdl.generate(**kw)
        except Exception as ex:
            if "assistant_model" in kw:                                  # speculative decoding failed: switch it off, answer normally
                _M["draft"] = None; S.setdefault("draft", {}).update(state="off", err=str(ex)[:160]); kw.pop("assistant_model")
                try:
                    with _GEN, torch.inference_mode(): mdl.generate(**kw)
                except Exception: st.on_finalized_text("", stream_end=True)
            else:
                S["models"]["llm"]["last_inference_error"] = str(ex)[:300]
                print("LLM generation failed:", str(ex)[:200], flush=True); st.on_finalized_text("", stream_end=True)
    th = threading.Thread(target=run, daemon=True); th.start(); t0 = time.time(); n = 0
    for piece in st:
        n += 1; yield piece
    th.join(); S["stats"]["llm_calls"] += 1; S["stats"]["tok_s"] = round(n / max(time.time() - t0, 1e-3), 1)
def llm_text(messages, **kw): return "".join(llm_stream(messages, **kw)).strip()

# ---------------------------------------------------------------- embeddings + RAG store
def embed(texts):
    import numpy as np
    if _M["embed"] is None: return None
    return np.asarray(_M["embed"].encode(list(texts), batch_size=64, normalize_embeddings=True, show_progress_bar=False), dtype="float32")
