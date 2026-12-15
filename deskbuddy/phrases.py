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

# What a character says in each scene when the scene has no meaning of its own (a button, Giro, A caso, a minute of
# scenes): several lines, one at random each time. These are the built-in extras; the character's sprites.json gives
# one line per scene, and your own lists (Impostazioni -> Le frasi) replace both. At most MAX_LINE characters (the board
# shows them on two lines).
MAX_LINE = 39
DEFAULT_SAY = {                                    # what any character says (the robot, your own mascots)
    "waving": 'Ciao!',
    "dancing": 'Si balla!',
    "jumping_happy": 'Evviva!',
    "walking": 'Faccio due passi',
    "laptop": 'Al lavoro!',
    "sleep": 'Zzz...',
    "lurking": 'Cucù!',
    "crab_walking": 'Di lato, di lato!',
    "jumping": 'Hop!',
    "pointing": 'Ehi, guarda qui!',
    "cloud": 'Che bel cielo...',
    "magnifier": 'Fammi indagare...',
    "racing_car": 'Che corsa!',
    "trumpet": "Un po' di musica!",
    "basketball": 'Canestro!',
    "skateboard": 'Guarda che salto!',
    "soccer": 'Gol!',
    "sailing": 'Si salpa!',
}
# per character: things it says itself, in its own voice (never its own name: it is the one talking)
CHAR_LINES: dict[str, dict[str, list[str]]] = {
    "cats": {
        "waving": ['Ciao ciao!'],
        "dancing": ['Miao, si balla!'],
        "jumping_happy": ['Evviva!'],
        "walking": ['Passeggio, miao'],
        "laptop": ['Miao, al lavoro'],
        "sleep": ['Ronf ronf...'],
        "lurking": ['Cucù!'],
        "crab_walking": ['Passetti di lato'],
        "jumping": ['Hop, miao!'],
        "pointing": ['Miao, guarda!'],
        "cloud": ['Che sofficezza...'],
        "magnifier": ['Annuso un indizio...'],
        "racing_car": ['Brum brum, miao!'],
        "trumpet": ['Un assolo jazz!'],
        "basketball": ['Canestro, miao!'],
        "skateboard": ["Tengo l'equilibrio!"],
        "soccer": ['Gol! Miao!'],
        "sailing": ['Terra in vista!'],
    },
    "dogs": {
        "waving": ['Bau bau!'],
        "dancing": ['Scodinzolo!'],
        "jumping_happy": ['Evviva, bau!'],
        "walking": ['A spasso!'],
        "laptop": ['Bau, al lavoro'],
        "sleep": ['Zzz... bau'],
        "lurking": ['Cucù!'],
        "crab_walking": ['Bau di lato!'],
        "jumping": ['Hop! Bau!'],
        "pointing": ['Bau, guarda!'],
        "cloud": ['Che nuvola morbida'],
        "magnifier": ['Seguo una pista...'],
        "racing_car": ['Fuoristrada! Bau!'],
        "trumpet": ['Rullo di tamburi!'],
        "basketball": ['La palla! Bau!'],
        "skateboard": ['Si va! Bau!'],
        "soccer": ['Gol! Bau!'],
        "sailing": ["All'arrembaggio!"],
    },
    "penguins": {
        "waving": ['Ciao ciao!'],
        "dancing": ['Si balla, pip!'],
        "jumping_happy": ['Evviva!'],
        "walking": ['Scivolo sul ghiaccio'],
        "laptop": ['Al lavoro, al fresco'],
        "sleep": ['Zzz... brrr'],
        "lurking": ['Cucù!'],
        "crab_walking": ['Passetti buffi'],
        "jumping": ['Hop, pip!'],
        "pointing": ['Guarda, pip!'],
        "cloud": ['Che freddo quassù!'],
        "magnifier": ['Indago, pip...'],
        "racing_car": ['Via sul bob!'],
        "trumpet": ["Un po' di violino"],
        "basketball": ['Canestro, pip!'],
        "skateboard": ['Scivolo veloce!'],
        "soccer": ['Gol! Pip!'],
        "sailing": ['Ghiaccio a dritta!'],
    },
    "pandas": {
        "waving": ['Ciao!'],
        "dancing": ['Si balla!'],
        "jumping_happy": ['Evviva!'],
        "walking": ['Due passi'],
        "laptop": ['Bambù e lavoro'],
        "sleep": ['Zzz... mmh'],
        "lurking": ['Cucù!'],
        "crab_walking": ['Passetti di lato'],
        "jumping": ['Hop!'],
        "pointing": ['Guarda qui!'],
        "cloud": ['Che pace quassù'],
        "magnifier": ['Fammi controllare...'],
        "racing_car": ['Si parte!'],
        "trumpet": ["Strimpello un po'"],
        "basketball": ['Canestro!'],
        "skateboard": ['Che equilibrio!'],
        "soccer": ['Gol!'],
        "sailing": ['Remo, remo...'],
    },
    "chiaretta": {
        "waving": ['Ciao!'],
        "dancing": ['Balliamo!'],
        "jumping_happy": ['Evviva!', 'Quel maledetto sorriso'],
        "walking": ['Due passi'],
        "laptop": ['Al lavoro!'],
        "sleep": ['Zzz...'],
        "lurking": ['Cucù!'],
        "crab_walking": ['Passetti di lato'],
        "jumping": ['Hop!'],
        "pointing": ['Ehi, guarda!'],
        "cloud": ['Testa tra le nuvole'],
        "magnifier": ["Qui c'è qualcosa..."],
        "racing_car": ['In macchina!'],
        "trumpet": ['La la la!'],
        "basketball": ['Avanti!', 'Calcio balilla!', 'Gira quella stecca!'],
        "skateboard": ['Skate!'],
        "soccer": ['Gol!'],
        "sailing": ["Quando la volpe non arriva all'uva...", 'Si salpa!'],
    },
}


def vary(text: str | None) -> str | None:
    if not text:
        return text
    opts = VARIANTS.get(text)
    if not opts:
        return text
    pick = random.choice([o for o in opts if o != _last.get(text)] or opts)
    _last[text] = pick
    return pick
