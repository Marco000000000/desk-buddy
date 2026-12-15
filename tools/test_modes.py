"""Tests for the modes (Da PC, Remota, Automatica, Compagnia) and the touch, with a fake clock and a fake board.

    python tools/test_modes.py          # exit code 1 if something fails

Nothing real is touched: the config, the usage history and the board are temporary or pretend; Claude Code is not run.
"""

from __future__ import annotations


import json
import sys
import tempfile
import time as _time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskbuddy.phrases import VARIANTS
from deskbuddy import activity as act_mod  # noqa: E402
from deskbuddy import cli  # noqa: E402
from deskbuddy.config import Config  # noqa: E402
from deskbuddy.engine import ANIMS, Engine  # noqa: E402
from deskbuddy.modes import REMOTE_EVENTS, REMOTE_STATES, Remote  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="deskbuddy-test-"))


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0          # a Tuesday, mid-morning UTC
    def __call__(self):
        return self.t
    def go(self, s):
        self.t += s


CLOCK = Clock()
_time.time = CLOCK                         # every module uses time.time(): they all follow the fake clock


class Board:
    """Just enough of DeviceManager: remembers every payload."""
    def __init__(self):
        self.sent, self.last_payload, self.last_sent_at = [], None, 0.0
        import queue
        self.replies = queue.Queue()
    def send(self, p):
        self.sent.append(dict(p)); self.last_payload = p; self.last_sent_at = CLOCK()
        return True
    def status(self):
        return {}
    def active(self):
        return self
    def plays(self):
        return [p["play"] for p in self.sent if "play" in p]


def new_engine(mode="pc", hours=True):
    cfg = Config(TMP / f"cfg-{CLOCK.t}.json")
    cfg["mode"] = mode
    cfg["activity"]["refresh_with_claude"] = False          # never run `claude -p`
    cfg["activity"]["auto_quiet_min"] = 0                    # (tested on its own in test_auto_quiet)
    e = Engine(cfg, Board())
    e.act.cache.read = lambda: None                          # never read the real ~/.claude.json
    e.act.remote = Remote(TMP / f"hist-{CLOCK.t}.json")
    e.act.in_hours = lambda now=None: hours
    return e


def hook(e, signal, **data):
    e.on_hook(signal, {"hook_event_name": "x", **data})


def run(e, seconds, step=1.0):
    end = CLOCK.t + seconds
    while CLOCK.t < end:
        CLOCK.go(step)
        e.tick()


FAILS = []


def check(name, ok, info=""):
    print(("  ok    " if ok else "  FAIL  ") + name + ("" if ok else f"   ({info})"))
    if not ok:
        FAILS.append(name)


# ---------------------------------------------------------------- Da PC: mentre lavora non "aspetta"
def test_pc_working():
    print("Da PC: mentre Claude lavora")
    e = new_engine("pc")
    b = e.device
    hook(e, "prompt")
    run(e, 30)                                     # the reaction to the prompt, then Claude works (no tool yet)
    walks = [p for p in b.sent[1:] if p.get("play") in ("walking", "crab_walking")]
    check("dopo il messaggio: niente camminata «in attesa»", not walks, [(p.get("play"), p.get("mn")) for p in walks])
    check("si vede al lavoro", e.loop.get("anim") == "laptop" and e.loop.get("working"), e.loop)
    hook(e, "stop")
    run(e, 20)
    check("finito: non è più «al lavoro»", not e.loop.get("working"), e.loop)


# ---------------------------------------------------------------- Da PC
def test_pc():
    print("Da PC")
    e = new_engine("pc")
    e.last_hook_at = CLOCK()                       # Claude Code is there
    b = e.device
    for _ in range(5):
        hook(e, "tool", tool_name="Read"); CLOCK.go(1)
    for _ in range(2):
        hook(e, "tool", tool_name="Edit"); CLOCK.go(1)
    b.sent.clear()
    run(e, 20)
    tools = [p for p in b.sent if p.get("play") in ("magnifier", "trumpet")]
    check("raffica Read×5 + Edit×2 in 20 s → solo magnifier (sta leggendo)", tools and set(p["play"] for p in tools) == {"magnifier"}, [p["play"] for p in tools])
    rd = [p for p in tools if p.get("mn") in VARIANTS["sta leggendo il codice"]]
    check("con il significato (mn) per la scheda", len(rd) == 1, [p.get("mn") for p in tools])
    b.sent.clear()
    for _ in range(4):
        hook(e, "tool", tool_name="Grep"); CLOCK.go(1)
    run(e, 20)
    check("altra raffica di Read entro 45 s → niente", "magnifier" not in b.plays(), b.plays())
    CLOCK.go(60); b.sent.clear()
    hook(e, "tool", tool_name="mcp__qualcosa__fai")
    run(e, 21)
    check("tool_name sconosciuto → laptop", "laptop" in b.plays(), b.plays())
    for name, anim in (("Bash", "basketball"), ("WebFetch", "sailing"), ("Task", "soccer"), ("Write", "trumpet")):
        CLOCK.go(60); b.sent.clear()
        hook(e, "tool", tool_name=name); run(e, 21)
        check(f"{name} → {anim}", anim in b.plays(), b.plays())
    CLOCK.go(60); b.sent.clear()
    hook(e, "compact"); run(e, 1)
    check("PreCompact → skateboard", "skateboard" in b.plays(), b.plays())
    CLOCK.go(60); b.sent.clear()
    hook(e, "notification", notification_type="idle_prompt"); run(e, 1)
    check("idle_prompt → crab_walking, senza avviso", "crab_walking" in b.plays() and not any("m" in p and p["m"] for p in b.sent), b.sent[-1:])
    # priority: stop drops the tools of the moment; a tool does not cover a stop
    CLOCK.go(120); b.sent.clear()
    for _ in range(3):
        hook(e, "tool", tool_name="Bash")
    hook(e, "stop"); run(e, 25)
    check("stop: saluta e cancella gli strumenti in sospeso", b.plays()[:1] == ["waving"] and "basketball" not in b.plays(), b.plays())
    # between hooks: only walking / face / laptop, then sleep
    CLOCK.go(30); b.sent.clear()
    run(e, 300, step=5)
    fill = set(b.plays())
    check("fra un hook e l'altro solo walking/face/laptop", fill and fill <= {"walking", "face", "laptop"}, fill)
    run(e, 600, step=10)
    check("dopo idle_min minuti dorme", e.loop.get("anim") == "sleep", e.loop)


def test_privacy():
    print("Privacy degli hook")
    import io
    sent = {}
    cli._post = lambda path, body, timeout=2.0: sent.update(body)
    secret = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "cat segreto"}, "prompt": "testo segreto",
              "transcript_path": "x"}
    sys.stdin = type("S", (), {"buffer": io.BytesIO(json.dumps(secret).encode())})()
    cli.cmd_hook("tool")
    sys.stdin = sys.__stdin__
    allowed = {"hook_event_name", "cwd", "session_id", "tool_name", "message", "notification_type", "source"}
    check("dal payload dell'hook passano solo i campi ammessi", set(sent["data"]) <= allowed and "segreto" not in json.dumps(sent), sent)


# ---------------------------------------------------------------- Remota
def feed(e, five, week=10.0, gap=600):
    CLOCK.go(gap)
    e.usage["week"] = week
    e._update_usage(five, CLOCK() + 3 * 3600, week, CLOCK() + 3 * 86400, CLOCK(), "test")


def test_remote():
    print("Remota")
    e = new_engine("remote")
    r = e.act.remote
    feed(e, 10); feed(e, 10)
    check("d = 0 → Calma", r.state == "calm", r.state)
    feed(e, 11)
    check("primo consumo del giorno → evento «si comincia!»", "first" in r.pending, r.pending)
    check("d piccolo → Leggero", r.state == "light", (r.state, r.last_d()))
    feed(e, 14)
    check("d fra 2 e 5 → Al lavoro, e «si accelera»", r.state == "work" and "faster" in r.pending, (r.state, r.pending))
    feed(e, 22)
    check("d > 5 → A tutta", r.state == "full", r.state)
    feed(e, 30); feed(e, 30); feed(e, 30)
    check("dopo ≥ 3 letture attive, 2 a zero → «pausa / ha finito»", "pause" in r.pending, r.pending)
    feed(e, 31); feed(e, 31); feed(e, 32)
    check("0 e attivo alternati → «a singhiozzo»", "hiccup" in r.pending, r.pending)
    feed(e, 85)
    check("sessione ≥ 80 % → didascalia gialla", r.warn == "si consuma in fretta", r.warn)
    feed(e, 98.5)
    check("sessione ≥ 98 % → Limite", r.state == "limit", r.state)
    feed(e, 2)
    check("azzerata dopo ≥ 50 % → «limite azzerato»", "reset" in r.pending, r.pending)
    feed(e, 2, week=60); feed(e, 2, week=5)
    check("reset settimanale → «settimana nuova»", "week" in r.pending, r.pending)
    for _ in range(8):
        feed(e, 2)
    check("fermo da più di 60 min → Riposo", r.state == "rest", r.state)
    e2 = new_engine("remote", hours=False)
    feed(e2, 10); feed(e2, 12)
    check("fuori orario → Riposo", e2.act.remote.state == "rest", e2.act.remote.state)
    # adaptive edges after 20 rises
    r3 = Remote(TMP / "hist-adapt.json")
    r3.rises = [(CLOCK(), float(x)) for x in range(1, 31)]
    lo, hi, how = r3.edges(CLOCK())
    check("con ≥ 20 aumenti le soglie diventano i percentili", 10 < lo < 11 and 20 < hi < 21 and "7 giorni" in how, (lo, hi))
    # the state's 3 scenes take turns, 20 s each: in a minute all of them
    e5 = new_engine("remote")
    e5.act.remote.state = "work"
    e5.act.remote.recheck = lambda now, ih: None
    e5.device.sent.clear()
    run(e5, 60)
    check("Remota: in un minuto girano tutte e 3 le scene dello stato", set(e5.device.plays()) == {"soccer", "basketball", "laptop"},
          e5.device.plays())
    # your own choices (the Personalizza window) replace the defaults
    from deskbuddy.modes import set_custom
    e6 = new_engine("remote")
    set_custom(e6.cfg, {"remote_states": {"work": ["dancing", "nonesiste"]}, "remote_events": {"first": "trumpet"}, "pc_filler": ["sleep"]})
    e6.act.remote.state = "work"; e6.act.remote.recheck = lambda now, ih: None
    e6.device.sent.clear(); run(e6, 45)
    check("Personalizza: lo stato usa le scene scelte (e scarta i nomi sconosciuti)", set(e6.device.plays()) == {"dancing"}, e6.device.plays())
    e6.act.remote.pending.append("first"); e6.device.sent.clear(); run(e6, 25)
    check("Personalizza: l'evento usa l'animazione scelta", "trumpet" in e6.device.plays(), e6.device.plays())
    set_custom(e6.cfg, {"remote_events": {"first": ["trumpet", "sailing"]}, "remote_states": {"rest": ["sleep", "cloud"]}})
    got = set()
    for _ in range(4):
        e6.act.remote.pending.append("first"); e6.device.sent.clear(); run(e6, 25); got |= set(e6.device.plays())
    check("Personalizza: un evento con più animazioni le alterna", {"trumpet", "sailing"} <= got, got)
    e6.act.remote.state = "rest"; e6.act.r_shown = None; e6.device.sent.clear(); run(e6, 50)
    check("Personalizza: Riposo con più scene le fa girare", {"sleep", "cloud"} <= set(e6.device.plays()), e6.device.plays())
    e7 = new_engine("pc"); e7.last_hook_at = CLOCK()
    e7.set_rules({"prompt": {"anims": ["pointing", "dancing"], "on": True}})
    seen = set()
    for _ in range(4):
        CLOCK.go(30); e7.device.sent.clear(); hook(e7, "prompt"); run(e7, 1); seen |= set(e7.device.plays())
    check("Personalizza: un segnale con più animazioni le alterna", {"pointing", "dancing"} <= seen, seen)
    # a simulated day: every scene of every state comes out at least once
    e4 = new_engine("remote")
    seen = set()
    for state, (_emo, _n, scenes, _m) in REMOTE_STATES.items():
        e4.act.remote.state = state
        e4.act.remote.zero_since = CLOCK()
        e4.act.remote.recheck = lambda now, ih: None
        e4.act.r_shown = None
        for _ in range(8):
            run(e4, 100, step=5)
        seen |= set(e4.device.plays())
    for ev in REMOTE_EVENTS:
        e4.act.remote.pending.append(ev); run(e4, 60, step=4)
    seen |= set(e4.device.plays())
    want = {a for st in REMOTE_STATES.values() for a in st[2]} | {a for a, _m in REMOTE_EVENTS.values()}
    check("in una giornata simulata ogni scena di Remota esce almeno una volta", want <= seen, want - seen)


# ---------------------------------------------------------------- Automatica
def test_auto():
    print("Automatica")
    e = new_engine("auto")
    hook(e, "session"); run(e, 5)
    check("parte in Da PC", e.act.effective_mode() == "pc", e.act.effective_mode())
    CLOCK.go(700)
    feed(e, 20, gap=60); feed(e, 24, gap=300)
    run(e, 5)
    check("niente hook da 10 min e consumi in salita → Remota", e.act.effective_mode() == "remote", e.act.auto_reason)
    check("e dice perché", e.act.auto_reason.startswith("Segue i consumi: niente da Claude Code"), e.act.auto_reason)
    hook(e, "prompt"); run(e, 2)
    check("al primo hook torna Da PC", e.act.effective_mode() == "pc", e.act.auto_reason)


# ---------------------------------------------------------------- Compagnia
def test_quiet():
    print("Compagnia")
    e = new_engine("quiet")
    e.act.reset_mode()
    run(e, 3)
    check("all'inizio gli occhietti, per un momento", e.loop.get("anim") == "face", e.loop)
    run(e, 8)
    check("poi lo schermo è spento", e.loop.get("anim") == "black", e.loop)
    b = e.device; b.sent.clear()
    times = []
    for _ in range(int(49 * 60 / 5)):
        CLOCK.go(5); e.tick()
        if b.sent and b.sent[-1].get("play") == "face" and (not times or CLOCK() - times[-1] > 60):
            times.append(CLOCK())
    gaps = [b2 - a for a, b2 in zip(times, times[1:])]
    check("occhietti ogni 3-6 minuti (vivacità 5, quella di serie)", times and all(3 * 60 - 10 <= g <= 6 * 60 + 10 for g in gaps), [round(g / 60, 1) for g in gaps])
    check("dopo gli occhietti si rispegne", "black" in b.plays(), b.plays()[-4:])
    b.sent.clear()
    start = None
    for _ in range(int(5 * 60 / 2)):
        CLOCK.go(2); e.tick()
        if start is None and b.sent and b.sent[-1].get("mn") in VARIANTS["Pausa? Alzati e bevi acqua"]:
            start = CLOCK()
        if start and b.sent[-1].get("play") == "black":
            break
    plays = b.plays()
    long_ = CLOCK() - start if start else 0
    check("pausa a 50 min: scena a caso con la frase, scena tranquilla, waving, spento", start is not None and ("sailing" in plays or "cloud" in plays)
          and "waving" in plays and plays[-1] == "black", plays)
    check("la pausa dura circa un minuto", 50 <= long_ <= 75, long_)
    check("con la frase sulla pausa", any(p.get("mn") in VARIANTS["Pausa? Alzati e bevi acqua"] for p in b.sent), [p.get("mn") for p in b.sent])
    n = new_engine("quiet", hours=False); n.act.reset_mode(); n.device.sent.clear()
    run(n, 3 * 3600, step=10)
    check("di notte: niente occhietti e niente pause", set(n.device.plays()) <= {"black"}, set(n.device.plays()))


# ---------------------------------------------------------------- tocco
def test_touch():
    print("Tocco e swipe")
    e = new_engine("quiet"); e.act.reset_mode(); run(e, 3)
    b = e.device; b.sent.clear()
    e.on_board_touch("tap"); run(e, 1)
    first = b.plays()[-1:]
    check("tocco: scena subito", first and first[0] not in ("black", "face"), b.plays())
    run(e, 40)
    e.on_board_touch("tap"); run(e, 1)
    check("ogni tocco riparte da 1 minuto", e.wake_until - CLOCK() > 55, e.wake_until - CLOCK())
    run(e, 61 + 8)
    check("finito il minuto torna alla modalità (Compagnia: occhietti, poi spento)", e.loop.get("anim") == "black", e.loop)
    ch = e.cfg["character"]
    e.on_board_touch("swipe", "right")
    check("swipe orizzontale: cambia personaggio e riattiva", e.cfg["character"] != ch and e.wake_until > CLOCK(), e.cfg["character"])
    m = e.cfg["mode"]
    e.on_board_touch("swipe", "down")
    check("swipe verticale: cambia modalità (e la scheda riceve md)", e.cfg["mode"] != m and b.sent[-1].get("md") == e.cfg["mode"], e.cfg["mode"])


def test_payload():
    print("Contratto")
    e = new_engine("pc")
    p = e.base_payload()
    check("payload con ts, bp, oh, md", all(k in p for k in ("ts", "bp", "oh", "md")), p)
    hook(e, "prompt"); run(e, 1)
    check("mn ≤ 32 caratteri", all(len(x.get("mn", "")) <= 32 for x in e.device.sent), [x.get("mn") for x in e.device.sent])
    check("le animazioni restano 19", len([a for a, _n, _k in ANIMS if a not in ("none", "alert")]) == 19)
    lg = e.triggers()
    check("triggers() espone il significato per ogni modalità", all(lg.get(m) for m in ("pc", "remote", "quiet", "auto"))
          and all("meaning" in x and "source" in x for x in lg["pc"]), list(lg))


def test_auto_quiet():
    print("Tranquilla da sola")
    e = new_engine("giro")
    e.cfg["activity"]["auto_quiet_min"] = 30
    for _ in range(int(29 * 60 / 10)):
        CLOCK.go(10); e.tick()
    check("prima dei 30 minuti resta nella sua modalità", e.act.effective_mode() == "giro", e.act.effective_mode())
    for _ in range(int(3 * 60 / 10)):
        CLOCK.go(10); e.tick()
    check("dopo 30 minuti senza niente: Tranquilla da sola", e.act.effective_mode() == "quiet" and e.loop.get("anim") in ("black", "face"),
          (e.act.effective_mode(), e.loop.get("anim")))
    e.on_board_touch("tap")
    CLOCK.go(2); e.tick()
    check("un tocco la riporta alla modalità di prima", e.act.effective_mode() == "giro" and not e.act.auto_quiet, e.act.effective_mode())
    for _ in range(int(5 * 60 / 10)):
        CLOCK.go(10); e.tick()
    check("e ricomincia a contare da zero", e.act.effective_mode() == "giro", e.act.effective_mode())
    check("la scheda riceve il tempo (aq)", e.base_payload().get("aq") == 30, e.base_payload().get("aq"))


if __name__ == "__main__":
    for t in (test_pc_working, test_pc, test_privacy, test_remote, test_auto, test_quiet, test_touch, test_payload, test_auto_quiet):
        try:
            t()
        except Exception:
            traceback.print_exc()
            FAILS.append(t.__name__)
    print("\n" + ("tutto ok" if not FAILS else f"{len(FAILS)} problemi: " + ", ".join(FAILS)))
    sys.exit(1 if FAILS else 0)
