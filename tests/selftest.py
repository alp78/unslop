#!/usr/bin/env python3
"""Check scan.py and facts.py after a change to them.

    python3 tests/selftest.py

Two promises are tested. A lost condition or denial is reported and a mere
rewording is not. A text that could not be read never passes for a clean one.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "plugins/unslop-fr/skills/unslop-fr/scripts"
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from facts import compare  # noqa: E402

PAD = {"fr": " Le contrat dure un an. La prestation comprend la surveillance des serveurs et la mise à jour du système.",
       "en": " The contract lasts one year and covers the monitoring of the servers and the update of the system."}
CHANGED, SAME = True, False
PAIRS = [
    ("fr", CHANGED, "Le service ne garantit pas le délai de reprise.", "Le service garantit le délai de reprise."),
    ("fr", CHANGED, "Le service ne garde que 30 jours de copies.", "Le service garde 30 jours de copies."),
    ("fr", CHANGED, "Le délai est garanti à moins que le client n’héberge le serveur.", "Le délai est garanti."),
    ("fr", CHANGED, "Le délai est garanti à moins d’une panne du fournisseur.", "Le délai est garanti."),
    ("fr", CHANGED, "Le tarif est fixe tant que le volume reste inférieur à 2 To.", "Le tarif est fixe."),
    ("fr", CHANGED, "Le tarif est fixe, excepté les frais de licence.", "Le tarif est fixe, frais de licence compris."),
    ("fr", CHANGED, "Nul ne peut effacer la copie pendant 30 jours.", "La copie est conservée pendant 30 jours."),
    ("fr", CHANGED, "L’agent doit demander un accord.", "L’agent demande un accord."),
    ("fr", SAME, "Le service ne garde que 30 jours de copies.", "Le service garde seulement 30 jours de copies."),
    ("fr", SAME, "La copie n’est accessible qu’au responsable.", "La copie est accessible uniquement au responsable."),
    ("fr", SAME, "L’agent ne doit pas effacer un dossier.", "Il est interdit à l’agent d’effacer un dossier."),
    ("fr", SAME, "Le délai n’est pas garanti, à moins qu’un accord écrit ne le prévoie.", "Le délai n’est pas garanti, sauf accord écrit."),
    ("fr", SAME, "Aucune copie ne quitte la Suisse, ni les logs.", "Les copies ne quittent jamais la Suisse, les logs non plus, sans exception aucune."),
    ("en", CHANGED, "The recovery time is not guaranteed unless agreed in writing.", "The recovery time is guaranteed when agreed in writing."),
    ("en", CHANGED, "The price is fixed as long as the volume stays below 2 TB.", "The price is fixed."),
    ("en", CHANGED, "Nobody can delete the copy for 30 days.", "The copy is kept for 30 days."),
    ("en", CHANGED, "Users can’t delete the copy.", "Users can delete the copy."),
    ("en", SAME, "The service keeps only 30 days of copies.", "The service keeps no more than 30 days of copies."),
]


def run(script: str, *args: str) -> tuple[int, str]:
    r = subprocess.run([sys.executable, "-B", str(HERE / script), *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    bad = 0

    def expect(ok: bool, what: str) -> None:
        nonlocal bad
        if not ok:
            bad += 1
            print("FAILED", what)

    for lang, changed, a, b in PAIRS:
        shift = compare(a + PAD[lang], b + PAD[lang])["shift"]
        expect(bool(shift) == changed, f"{'missed' if changed else 'false alarm'}: {a} => {b} {shift}")
    gap = compare("Book a visit." + PAD["en"], "Book a visit. [TO COMPLETE: Booking Link]" + PAD["en"])
    expect(not gap["added"], f"a gap marker counted as an added fact: {gap['added']}")
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        for p, t in {"a/x.md": "# Page\n\nLes copies restent en Suisse.\n", "b/x.md": "# Page\n\nLes copies restent en Suisse.\n", "a/gone.md": "Un autre texte.\n",
                     "c/y.md": "Un autre texte.\n", "empty.md": "", "bad.docx": "no", "bad.pdf": "no"}.items():
            Path(p).parent.mkdir(exist_ok=True)
            Path(p).write_text(t)
        os.mkdir("none")
        for args in (["absent.md"], ["none"], ["empty.md"], ["bad.docx"], ["bad.pdf"], ["https://example.com/"], ["a/x.md", "typo.md"], ["a/x.md", "typo.md", "--rank"]):
            code, out = run("scan.py", *args)
            expect(code == 2 and "Traceback" not in out, f"scan.py {' '.join(args)}: exit {code}")
        code, out = run("scan.py", "a/x.md")
        expect(code == 0, f"scan.py a/x.md: exit {code}")
        for want, args in ((0, ["a/x.md", "b/x.md"]), (1, ["a", "b"]), (2, ["a", "c"]), (2, ["absent.md", "a/x.md"]), (2, ["a", "absent"]), (2, ["a/x.md", "empty.md"]),
                           (2, ["a/x.md", "b/x.md", "--source", "absent.md"])):
            code, out = run("facts.py", *args)
            expect(code == want and "Traceback" not in out, f"facts.py {' '.join(args)}: exit {code} instead of {want}")
        os.chdir("/")
    print("all passed" if not bad else f"{bad} failed")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
