"""Different words for the same moment: the line under the character (`mn`) changes every time, so it does not feel
like a fixed label. They are the character speaking (a message from it, first person), not a description. `vary(text)` returns one of the variants of `text` (never the same twice in a row); a text with no
variants (or with numbers in it, like "nessun hook da 10 min") comes back as it is.

Every variant fits the board's line (at most ~28 characters, no emoji: the board's font has none).
"""

from __future__ import annotations

import random

# Words in the style of Claude Code's own spinner ("Clauding...", "Pondering..."): mixed in while Claude works.
# (Claude Code does not pass its spinner text to the hooks, so these are ours, in the same spirit. "..." because the
# board's font has no ellipsis character.)
CLAUDE_STYLE = ["Clauding...", "Pondering...", "Noodling...", "Brewing...", "Cogitating...", "Percolating...",
                "Musing...", "Conjuring...", "Simmering...", "Tinkering...", "Mulling...", "Crafting..."]

# The keys are the meanings (as in the legend); the variants are what the character SAYS: a message from it, in the
# first person ("messaggio ricevuto", "sto leggendo il codice"), never a description of it ("gli hai scritto").
VARIANTS: dict[str, list[str]] = {
    # Segue Claude (from Claude Code's hooks)
    "gli hai scritto": ["messaggio ricevuto", "ci penso io", "letto, ci lavoro", "ricevuto!", "arrivo!", "Clauding...", "Pondering..."],
    "ha finito il turno": ["fatto!", "ecco qua", "risposta pronta", "tocca a te", "finito, guarda!"],
    "sta leggendo il codice": ["sto leggendo il codice", "studio i file", "do un'occhiata al codice", "cerco nel progetto", "leggo con attenzione"],
    "sta scrivendo codice": ["sto scrivendo codice", "modifico i file", "scrivo nuove righe", "sistemo il codice", "aggiusto una cosa"],
    "esegue un comando": ["lancio un comando", "provo nel terminale", "faccio girare una cosa", "eseguo, un attimo"],
    "naviga sul web": ["cerco su internet", "leggo una pagina web", "mi documento online", "vado a vedere sul web"],
    "lavora in squadra": ["chiamo un aiutante", "divido il lavoro", "lavoro in squadra", "gioco di squadra!"],
    "è al lavoro": ["ci sto lavorando", "lavori in corso", "sono concentrato"] + CLAUDE_STYLE,
    "riassume per fare spazio": ["faccio un riassunto", "metto in ordine", "libero un po' di memoria", "riassumo e riparto"],
    "ha finito e ti aspetta": ["ho finito, ti aspetto", "tocca a te ora", "pronto per altro", "aspetto te"],
    "usato da un'altra parte": ["lavoro da un'altra parte", "sono su un altro PC", "lavoro altrove"],
    "sessione avviata": ["eccomi, pronto!", "si comincia!", "nuova sessione, ciao!", "sono qui"],
    "consumi oltre la soglia": ["occhio ai consumi!", "sto usando parecchio", "mi avvicino al limite"],
    "limite azzerato": ["si riparte da zero!", "di nuovo tutto libero", "energie ricaricate!"],
    "uso intenso": ["sto consumando in fretta", "vado fortissimo", "a tutto gas!"],
    "nessuna attività": ["tutto fermo qui", "nessuna novità", "silenzio..."],
    "appuntamento della settimana": ["è il momento!", "il nostro appuntamento!"],
    "chiede un permesso": ["mi serve il tuo sì", "posso procedere?", "aspetto il via libera", "mi confermi?"],
    "ti aspetta": ["ho bisogno di te", "guarda il PC!", "ti aspetto", "ci sei?"],
    # between two hooks: waiting (turn over) or working (turn still going)
    "in attesa": ["aspetto il prossimo passo", "pronto quando vuoi", "nessuna novità", "pausa caffè", "sono qui"],
    "sta lavorando": ["sto lavorando", "ci sto pensando", "lavori in corso", "preparo la risposta", "un attimo, penso"] + CLAUDE_STYLE,
    # Segue i consumi: states and events
    "tutto tranquillo": ["tutto tranquillo", "calma piatta", "mi godo la calma", "nessuna fretta"],
    "lavoro leggero": ["lavoro con calma", "qualche richiesta", "vado piano piano"],
    "al lavoro": ["sto lavorando sodo", "bel ritmo!", "tanto da fare"],
    "a tutta velocità": ["vado a tutta!", "a tutto gas!", "non mi fermo più"],
    "riposo": ["mi riposo", "faccio un pisolino", "pausa lunga"],
    "limite raggiunto": ["sono al limite", "aspetto di ripartire", "fermo, ho finito i giri"],
    "si comincia!": ["si comincia!", "via, partiamo!", "primo lavoro!"],
    "pausa / ha finito": ["faccio una pausa", "mi fermo un po'", "ho smesso, per ora"],
    "si accelera": ["accelero!", "vado più veloce", "il ritmo sale"],
    "a singhiozzo": ["lavoro a scatti", "un po' sì, un po' no", "a singhiozzo"],
    "settimana nuova": ["settimana nuova!", "si riparte!", "nuova settimana, ciao!"],
    "buon weekend": ["buon weekend!", "è weekend!", "relax del weekend"],
    # Tranquilla (these already talk to you)
    "Pausa? Alzati e bevi acqua": ["Pausa? Alzati e bevi acqua", "Sgranchisci le gambe", "Un bicchiere d'acqua?",
                                   "Riposa gli occhi un attimo", "Alzati e fai due passi", "Guarda lontano per un po'",
                                   "Respira, fai una pausa", "Stiracchiati un momento", "Apri la finestra?", "Muovi un po' le spalle"],
    "Bentornato!": ["Bentornato!", "Eccoti di nuovo!", "Si riparte!", "Pronto?"],
    "ti tengo compagnia": ["ti tengo compagnia", "sono qui", "ti guardo lavorare", "ciao!", "tutto bene?"],
}

_last: dict[str, str] = {}


def vary(text: str | None) -> str | None:
    if not text:
        return text
    opts = VARIANTS.get(text)
    if not opts:
        return text
    pick = random.choice([o for o in opts if o != _last.get(text)] or opts)
    _last[text] = pick
    return pick
