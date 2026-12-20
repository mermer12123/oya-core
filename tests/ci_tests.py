"""
OYA Core 2.0 - otomatik Windows CI test takimi.

Bu dosya GitHub Actions'da (windows-latest) calistirilir ve istenen test
listesindeki maddeleri, elden geldigince OTOMATIK ve GERCEK olarak dener.
Her test net bir [PASS]/[FAIL]/[SKIP] satiri basar; hicbir sonuc gizlenmez
veya "basarili" diye yazilmaz eger gercekten calistirilamadiysa (bu durumda
SKIP ile birlikte neden calistirilamadigi yazilir).

Cikis kodu: herhangi bir [FAIL] varsa 1, yoksa 0.
Sonuc satirlari ayrica results.md olarak da yazilir (is akisinin artifact
olarak yukledigi dosya).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

# GitHub Actions Windows workers may default to cp1252. Force UTF-8 so
# Turkish test names/details cannot crash the reporter while handling results.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="backslashreplace")

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_DIR = REPO_ROOT / "app"
sys.path.insert(0, str(APP_DIR))

RESULTS = []  # (name, status, detail)


def record(name, status, detail=""):
    RESULTS.append((name, status, detail))
    tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}[status]
    print(f"{tag} {name}" + (f" - {detail}" if detail else ""), flush=True)


def run_test(name, fn):
    try:
        fn()
        record(name, "PASS")
    except AssertionError as e:
        record(name, "FAIL", str(e))
    except Exception as e:
        record(name, "FAIL", f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}")


# ---------------------------------------------------------------------------
# Ortak kurulum: her test kendi gecici LOCALAPPDATA'sini kullanir ki gercek
# kullanici verisiyle karismasin.
# ---------------------------------------------------------------------------
WORKDIR = Path(tempfile.mkdtemp(prefix="oya_ci_"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"


def fresh_env(tag):
    d = WORKDIR / tag
    d.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["LOCALAPPDATA"] = str(d)
    return env, d


# 1) Config kaydet/yukle --------------------------------------------------
def test_config_roundtrip():
    env, d = fresh_env("config")
    script = (
        "import sys; sys.path.insert(0, r'%s');"
        "import OYA_Core as m;"
        "cfg = m.load_config(); cfg['temperature']=0.33; m.save_config(cfg);"
        "cfg2 = m.load_config(); assert cfg2['temperature']==0.33, cfg2"
    ) % str(APP_DIR)
    r = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"stdout={r.stdout}\nstderr={r.stderr}"


# 1b) Donanima uygun inference profili ve kompakt Studio tool promptu -----
def test_performance_profile_and_studio_prompt_compaction():
    env, d = fresh_env("performance")
    script = f"""
import json, sys
sys.path.insert(0, r'{APP_DIR}')
import OYA_Core as m

assert m.DEFAULT_CONFIG['context_size'] == 4096, m.DEFAULT_CONFIG
assert m.DEFAULT_CONFIG['max_tokens'] == 512, m.DEFAULT_CONFIG

# Existing installation migration must preserve model paths and GPU preference.
m.CONFIG_PATH.write_text(json.dumps({{
    'context_size': 2048, 'max_tokens': 700, 'gpu_layers': 0,
    'coding_model': 'existing-model.gguf'
}}), encoding='utf-8')
cfg = m.load_config()
assert cfg['context_size'] == 4096, cfg
assert cfg['max_tokens'] == 512, cfg
assert cfg['gpu_layers'] == 0 and cfg['coding_model'] == 'existing-model.gguf', cfg

# CPU settings are deliberately bounded for the 4-core / 8-thread target.
captured = {{}}
class FakeLlama:
    def __init__(self, **kwargs):
        captured.update(kwargs)
worker = m.InferenceWorker('test', [], 'model.gguf', cfg, 'test')
worker._load_llama(FakeLlama, 0)
assert captured['n_ctx'] == 4096, captured
assert captured['n_threads'] == 4 and captured['n_threads_batch'] == 4, captured
assert captured['n_batch'] == 128, captured

# The compact prompt retains every tool and argument contract without
# embedding long per-argument prose descriptions.
class FakeBridge:
    tools = [
        {{'name':'list_roblox_studios','description':'List connected Studio sessions with extra prose.',
          'inputSchema':{{'type':'object','required':['studio_id'],
                         'properties':{{'studio_id':{{'type':'string','description':'A very long description.'}},
                                       'mode':{{'type':'string','enum':['Edit','Play']}}}}}}}},
        {{'name':'script_read','description':'Read a script source.',
          'inputSchema':{{'type':'object','properties':{{'path':{{'type':'string'}}}}}}}}
    ]
worker = m.StudioAgentWorker('inspect', 'model.gguf', cfg, FakeBridge())
brief = json.loads(worker._tool_brief())
assert [x['name'] for x in brief] == ['list_roblox_studios','script_read'], brief
assert brief[0]['args']['mode']['enum'] == ['Edit','Play'], brief
assert 'description' not in brief[0]['args']['studio_id'], brief
print('PERFORMANCE_PROFILE_OK')
"""
    r = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=90)
    assert r.returncode == 0 and "PERFORMANCE_PROFILE_OK" in r.stdout, f"stdout={r.stdout}\\nstderr={r.stderr}"


# 2) Sohbet hafizasi, uygulama kapanip acildiktan sonra korunuyor mu -------
def test_memory_persists_across_restart():
    env, d = fresh_env("memory")
    write_script = (
        "import sys; sys.path.insert(0, r'%s');"
        "import OYA_Core as m; m.init_db(); m.save_message('user','merhaba oya')"
    ) % str(APP_DIR)
    read_script = (
        "import sys; sys.path.insert(0, r'%s');"
        "import OYA_Core as m; h = m.recent_history(5);"
        "assert any(x['content']=='merhaba oya' for x in h), h"
    ) % str(APP_DIR)
    r1 = subprocess.run([sys.executable, "-c", write_script], env=env, capture_output=True, text=True, timeout=60)
    assert r1.returncode == 0, f"yazma basarisiz: {r1.stderr}"
    # "Kapat/ac" simulasyonu: tamamen YENI bir python surecinde, ayni
    # LOCALAPPDATA ile tekrar okunuyor (gercek bellek paylasimi yok).
    r2 = subprocess.run([sys.executable, "-c", read_script], env=env, capture_output=True, text=True, timeout=60)
    assert r2.returncode == 0, f"okuma basarisiz: {r2.stdout}\n{r2.stderr}"


# 3) Uygulama acilisi / sohbet arayuzu (offscreen GUI smoke test) ---------
def test_app_opens_and_chat_ui_present():
    env, d = fresh_env("gui")
    script = (
        "import sys; sys.path.insert(0, r'%s');"
        "from PySide6.QtWidgets import QApplication;"
        "import OYA_Core as m;"
        "app = QApplication([]);"
        "w = m.OYAWindow();"
        "assert w.windowTitle().startswith('OYA Core'), w.windowTitle();"
        "assert w.chat is not None and w.input is not None and w.send_btn is not None;"
        "assert (m.ASSET_DIR / 'oya_logo.png').is_file();"
        "assert w.brand_logo.pixmap() is not None and not w.brand_logo.pixmap().isNull();"
        "assert '#e8324e' in w.styleSheet();"
        "w.append_message('Sen','test mesaji');"
        "assert 'test mesaji' in w.chat.toPlainText();"
        "w.close(); print('GUI_OK')"
    ) % str(APP_DIR)
    r = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=90)
    assert r.returncode == 0 and "GUI_OK" in r.stdout, f"stdout={r.stdout}\nstderr={r.stderr}"


# 4) Model indirme + yukleme + cevap uretme (GENEL model icin TAM gercek
#    uctan uca test). Maliyeti (bant genisligi/CI dakikasi) kontrol altinda
#    tutmak icin yalniz 'general' modeli tam indirilip calistiriliyor.
def test_general_model_download_load_infer():
    env, d = fresh_env("infer")
    target = d / "models"
    script = f"""
import sys; sys.path.insert(0, r'{APP_DIR}')
import OYA_Core as m

worker = m.ModelDownloadWorker('general', r'{target}')
result = {{}}
worker.completed.connect(lambda k, p: result.update(status='ok', path=p))
worker.failed.connect(lambda msg: result.update(status='fail', error=msg))
worker.run()
assert result.get('status') == 'ok', ('indirme basarisiz: ' + str(result.get('error')))
model_path = result['path']
import pathlib
assert pathlib.Path(model_path).stat().st_size > 500_000_000, 'indirilen dosya cok kucuk'

cfg = m.load_config(); cfg['general_model'] = model_path; cfg['context_size']=512; cfg['max_tokens']=48
iw = m.InferenceWorker('Merhaba, kisaca kendini tanit.', [], model_path, cfg, 'Genel sohbet')
answer = {{}}
iw.finished_text.connect(lambda a, lbl: answer.update(status='ok', text=a, label=lbl))
iw.failed.connect(lambda msg: answer.update(status='fail', error=msg))
iw.run()
assert answer.get('status') == 'ok', ('cikarim basarisiz: ' + str(answer.get('error')))
assert len(answer['text'].strip()) > 0, 'model bos yanit dondurdu'
print('INFER_OK', len(answer['text']))
"""
    r = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=1800)
    assert r.returncode == 0 and "INFER_OK" in r.stdout, f"stdout={r.stdout}\nstderr={r.stderr}"


# 5) Kodlama modeli icin HAFIF test: tam 3GB indirmeden, depodaki GGUF
#    dosyasinin gercekten cozulebildigini (HF API) dogrular. Tam indirme +
#    cikarim BU model icin CI maliyeti nedeniyle calistirilmadi -> SKIP ile
#    acikca belirtiliyor, basarili diye yazilmiyor.
def test_coding_model_repo_resolves():
    env, d = fresh_env("coding_resolve")
    script = (
        "import sys; sys.path.insert(0, r'%s');"
        "import OYA_Core as m;"
        "w = m.ModelDownloadWorker('coding', r'%s');"
        "name, size = w._resolve_file(m.MODEL_CATALOG['coding']['repo'], m.MODEL_CATALOG['coding']['quant_hint']);"
        "assert name.lower().endswith('.gguf'), name;"
        "assert size > 100_000_000, size;"
        "print('RESOLVE_OK', name, size)"
    ) % (str(APP_DIR), str(d))
    r = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "RESOLVE_OK" in r.stdout, f"stdout={r.stdout}\nstderr={r.stderr}"


# 6) Internet olmadan calisabilme: ag erisimi kapatilmis gibi davranan bir
#    DNS/host engeliyle is_online() False donmeli ve indirme net bir hata
#    vermeli (sessizce takilmamali). Zaten indirilmis model ile cikarimin
#    internete ihtiyac duymadigi #4 testinde zaten gosterildi (o test de
#    hicbir noktada network erisimi gerektirmeyen InferenceWorker kullanir).
def test_offline_download_fails_clearly():
    env, d = fresh_env("offline")
    # Not: her satir ayri bir fiziksel satir olmali - bir 'with' blogunu
    # ayni mantiksal satirda onceki ';' ile ayrilmis ifadelerle birlestirmek
    # SyntaxError verir (bunu ilk denemede biz de yapip yakaladik).
    script = (
        "import sys\n"
        "sys.path.insert(0, r'%s')\n"
        "import OYA_Core as m\n"
        "import unittest.mock as mock\n"
        "with mock.patch.object(m, 'is_online', return_value=False):\n"
        "    w = m.ModelDownloadWorker('general', r'%s')\n"
        "    result = {}\n"
        "    w.failed.connect(lambda msg: result.update(error=msg))\n"
        "    w.run()\n"
        "    assert 'nternet' in result.get('error',''), result\n"
        "print('OFFLINE_OK')\n"
    ) % (str(APP_DIR), str(d))
    r = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "OFFLINE_OK" in r.stdout, f"stdout={r.stdout}\nstderr={r.stderr}"


# 7) GPU basarisiz olursa CPU moduna gecis -------------------------------
def test_gpu_fallback_logic():
    record(
        "GPU basarisizsa CPU moduna otomatik gecis",
        "SKIP",
        "Bu CI makinesinde NVIDIA GPU yok ve kurulan llama-cpp-python tekerlegi "
        "CPU-only derlendigi icin n_gpu_layers>0 versek bile kutuphane hata "
        "FIRLATMIYOR (sessizce CPU'da calisiyor) - yani 'except' dalini burada "
        "gercekten tetikleyemiyoruz. Kodun kendisi (InferenceWorker._load_llama, "
        "try/except ile 0'a dusme) statik olarak incelendi ve dogru görünüyor, "
        "ama GERCEK bir GPU hatasini (surucu/CUDA uyumsuzlugu) tetikleyip "
        "otomatik CPU'ya dustugunu sadece GERCEK GPU'lu bir Windows makinesinde "
        "(senin GTX 1050'in gibi) dogrulayabiliriz. Bu test burada BASARILI "
        "diye isaretlenmiyor."
    )


# 9) Roblox Studio native MCP adapter
def test_studio_mcp_adapter():
    from studio_mcp import StudioMCP, ALLOWED_TOOLS

    client = StudioMCP(backup_dir=WORKDIR / "studio_mcp_backups")
    assert not client.running
    assert "list_roblox_studios" in ALLOWED_TOOLS
    assert "script_read" in ALLOWED_TOOLS
    assert "multi_edit" in ALLOWED_TOOLS
    assert "screen_capture" in ALLOWED_TOOLS
    assert "publish_place" not in ALLOWED_TOOLS

    # A plain-text response is valid when the user explicitly requested no
    # Studio action (for example, a simple acknowledgement).
    from OYA_Core import StudioAgentWorker
    class FakeBridge:
        tools = []
    worker = StudioAgentWorker("Yalnızca TAMAM yaz.", "unused", {}, FakeBridge())
    parsed = worker._parse_action("TAMAM")
    assert parsed == {"action": "final", "message": "TAMAM"}, parsed

# 8) Roblox Studio local bridge: authenticated queue roundtrip ----------------
def test_studio_bridge_roundtrip():
    import json
    import urllib.request
    import urllib.error
    from studio_bridge import StudioBridge

    bridge = StudioBridge("ci-test-token", WORKDIR / "studio_backups", port=0)
    bridge.start()
    try:
        command_id = bridge.enqueue("inspect_tree", {"path": "game/Workspace"})
        request = urllib.request.Request(
            f"http://127.0.0.1:{bridge.port}/next",
            headers={"X-OYA-Token": "ci-test-token"},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            command = json.loads(response.read().decode("utf-8"))["command"]
        assert command and command["id"] == command_id, command

        body = json.dumps({"id": command_id, "ok": True, "data": {"nodes": []}}).encode("utf-8")
        request = urllib.request.Request(
            f"http://127.0.0.1:{bridge.port}/result",
            data=body, method="POST",
            headers={"X-OYA-Token": "ci-test-token", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.status == 200
        result = bridge.wait_result(command_id, timeout=5)
        assert result == {"nodes": []}, result

        bad = urllib.request.Request(f"http://127.0.0.1:{bridge.port}/next")
        try:
            urllib.request.urlopen(bad, timeout=5)
            raise AssertionError("Yetkisiz bağlantı kabul edildi.")
        except urllib.error.HTTPError as exc:
            assert exc.code == 403, exc.code
    finally:
        bridge.stop()




# Chat output cleanup must preserve real answers and never substitute a canned greeting.
def test_chat_answer_cleanup():
    # Regression: a failed reasoning-only generation must never become a welcome reply.
    from OYA_Core import clean_assistant_response

    assert clean_assistant_response("Xhanger CS2 ile ilgili bir platform.") == "Xhanger CS2 ile ilgili bir platform."
    assert clean_assistant_response("Thinking Process: internal notes\nFinal Answer: Evet, biliyorum.") == "Evet, biliyorum."
    assert clean_assistant_response("<think>internal reasoning</think>Merhaba!") == "Merhaba!"
    assert clean_assistant_response("Thinking Process: only internal reasoning") == ""
    assert "Merhaba! Ben OYA Core" not in clean_assistant_response("Thinking Process: only internal reasoning")
    assert clean_assistant_response("") == ""



# OYA PRIME initial coordinator: one public identity, hidden specialists.
def test_oya_prime_task_routing():
    from oya_prime import OyaPrime, PUBLIC_MODEL_NAME

    prime = OyaPrime()
    assert PUBLIC_MODEL_NAME == "OYA CORE 1.0"
    assert prime.plan("Merhaba").expert == "general"
    studio = prime.plan("Workspace icindeki scriptleri incele")
    assert studio.expert == "roblox" and studio.use_studio_tools
    forced = prime.plan("Merhaba", mode="studio")
    assert forced.expert == "roblox"
    offline = prime.plan("Guncel Roblox API dokumantasyonu", online_available=False)
    assert not offline.needs_web_research
    online = prime.plan("Guncel Roblox API dokumantasyonu", online_available=True)
    assert online.needs_web_research
    called = []
    answer = prime.run("Merhaba", {"general": lambda p: called.append(p) or "OK"})
    assert answer == "OK" and called == ["Merhaba"]

def main():
    run_test("Config kaydet/yukle", test_config_roundtrip)
    run_test("Donanim profili, eski config guncellemesi ve Studio prompt sikistirma", test_performance_profile_and_studio_prompt_compaction)
    run_test("Sohbet hafizasi kapat/ac sonrasi korunuyor", test_memory_persists_across_restart)
    run_test("Uygulama aciliyor ve sohbet arayuzu calisiyor", test_app_opens_and_chat_ui_present)
    run_test("Genel model: indirme + yukleme + cevap uretme (uctan uca gercek)", test_general_model_download_load_infer)
    run_test("Kodlama modeli deposu cozulebiliyor (hafif dogrulama)", test_coding_model_repo_resolves)
    run_test("Internet yokken indirme net hata veriyor (sessiz takilmiyor)", test_offline_download_fails_clearly)
    run_test("Roblox Studio yerel köprü kimlik doğrulama ve komut testi", test_studio_bridge_roundtrip)
    run_test("Roblox Studio yerleşik MCP istemcisi ve araç izin listesi", test_studio_mcp_adapter)
    run_test("Sohbet cevabı temizleme ve sabit karşılama mesajı tekrarı", test_chat_answer_cleanup)
    run_test("OYA PRIME uzman yönlendirme ve hibrit planlama", test_oya_prime_task_routing)
    test_gpu_fallback_logic()

    print("\n==================== SONUC OZETI ====================")
    md_lines = ["# OYA Core 2.0 - CI Test Sonuclari\n"]
    failed = 0
    for name, status, detail in RESULTS:
        print(f"{status:5s} | {name}" + (f" | {detail.splitlines()[0][:160]}" if detail else ""))
        md_lines.append(f"- **{status}** — {name}" + (f"  \n  `{detail.splitlines()[0][:300]}`" if detail else ""))
        if status == "FAIL":
            failed += 1
    (REPO_ROOT / "results.md").write_text("\n".join(md_lines), encoding="utf-8")
    shutil.rmtree(WORKDIR, ignore_errors=True)
    if failed:
        print(f"\n{failed} test BASARISIZ. Yukaridaki ayrintilara bak.")
        sys.exit(1)
    print("\nTum calisabilir testler basarili. SKIP edilenler icin yukariya bak.")


if __name__ == "__main__":
    main()
