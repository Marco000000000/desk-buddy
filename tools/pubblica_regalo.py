"""Pubblica la copia anonima del repository (quella del QR) con lo stato attuale di `main`.

    python tools/pubblica_regalo.py              (dalla cartella del repository)

Ogni volta che la rilanci aggiunge un commit con le ultime modifiche: l'indirizzo non cambia,
quindi il QR (sulla scheda e sul foglio) resta giusto. Le release della copia restano dove sono.

Cosa fa:
  - prende i file di `main` così come sono su GitHub (niente file non salvati, niente cronologia:
    i commit vecchi hanno il tuo nome e restano solo qui);
  - toglie quelli che non vanno nella copia (EXCLUDE);
  - nei testi cambia i link a questo repository con quelli della copia (README, release, firmware);
  - fa un commit con un autore anonimo e lo manda alla copia.

L'indirizzo della copia è in tools/regalo_url.txt (lo stesso del QR nel firmware).
Al primo invio Git chiede di accedere: entra con l'account anonimo, non con il tuo.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL = "Marco000000000/desk-buddy"                   # i link a questo repository...
AUTHOR = ("Clawdy", "clawdy@users.noreply.github.com")   # ...e chi firma i commit della copia
EXCLUDE = {"NOTE_AGENTI.md"}                             # diario di lavoro: resta solo qui
TEXT = {".md", ".html", ".yml", ".txt", ".py", ".js", ".bat", ".ps1", ".spec", ".h", ".cpp", ".ino"}


def git(*args: str, cwd: Path, quiet: bool = False) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0 and not quiet:
        sys.exit(f"git {' '.join(args)}: {out.stderr.strip() or out.stdout.strip()}")
    return out.stdout.strip()


def anon_env() -> dict:
    env = dict(os.environ)
    env.update(GIT_AUTHOR_NAME=AUTHOR[0], GIT_AUTHOR_EMAIL=AUTHOR[1],
               GIT_COMMITTER_NAME=AUTHOR[0], GIT_COMMITTER_EMAIL=AUTHOR[1])
    return env


def main() -> None:
    url = (ROOT / "tools" / "regalo_url.txt").read_text(encoding="utf-8").strip().rstrip("/")
    slug = url.split("github.com/", 1)[1]                # es. deskbuddy-regalo/deskbuddy
    remote = os.environ.get("REGALO_REMOTE") or f"https://{slug.split('/')[0]}@github.com/{slug}.git"  # col nome: Git chiede l'account giusto
    ref = sys.argv[1] if len(sys.argv) > 1 else "origin/main"

    print(f"Prendo {ref} da GitHub…")
    git("fetch", "origin", "main", cwd=ROOT)
    archive = subprocess.run(["git", "archive", "--format=tar", ref], cwd=ROOT, capture_output=True, check=True).stdout
    version = git("log", "-1", "--format=%h %cd", "--date=short", ref, cwd=ROOT)

    with tempfile.TemporaryDirectory(prefix="regalo-") as tmp:
        work = Path(tmp) / "copia"
        print(f"Scarico la copia {url}…")
        # (un repository appena creato e vuoto si clona lo stesso: il primo invio lo riempie)
        if subprocess.run(["git", "clone", "--quiet", remote, str(work)]).returncode != 0:
            sys.exit(f"Non riesco a scaricare {url}: l'hai creato su GitHub (pubblico) con l'account anonimo?")
        if git("ls-remote", "--heads", "origin", "main", cwd=work):     # si riparte dall'ultimo commit della copia
            git("fetch", "--quiet", "origin", "main", cwd=work)
            git("checkout", "--quiet", "-B", "main", "FETCH_HEAD", cwd=work)

        for p in work.iterdir():                         # via tutto tranne .git: i file tolti spariscono anche là
            if p.name != ".git":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        with tarfile.open(fileobj=io.BytesIO(archive)) as t:
            t.extractall(work, filter="data") if sys.version_info >= (3, 12) else t.extractall(work)
        for name in EXCLUDE:
            (work / name).unlink(missing_ok=True)

        changed = []
        for f in work.rglob("*"):
            if f.is_file() and f.suffix.lower() in TEXT and ".git" not in f.parts:
                try:
                    s = f.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                if ORIGINAL in s:
                    f.write_text(s.replace(ORIGINAL, slug), encoding="utf-8")
                    changed.append(str(f.relative_to(work)))
        if changed:
            print("Link cambiati in: " + ", ".join(sorted(changed)))

        leftover = [str(f.relative_to(work)) for f in work.rglob("*") if f.is_file() and ".git" not in f.parts
                    and ORIGINAL.split("/")[0].lower().encode() in f.read_bytes().lower()]
        if leftover:
            sys.exit("Il tuo nome utente è ancora in: " + ", ".join(leftover) + " (non ho pubblicato niente)")

        git("add", "-A", cwd=work)
        if not git("status", "--porcelain", cwd=work):
            print("La copia è già uguale: niente da pubblicare.")
            return
        subprocess.run(["git", "commit", "--quiet", "-m", f"Aggiornamento ({version})"], cwd=work, env=anon_env(), check=True)
        print("Pubblico… (se Git chiede di accedere, usa l'account anonimo)")
        if subprocess.run(["git", "push", "--quiet", "origin", "HEAD:main"], cwd=work).returncode != 0:
            sys.exit("Invio non riuscito: leggi il messaggio qui sopra.")
    print(f"Fatto: {url}")


if __name__ == "__main__":
    main()
