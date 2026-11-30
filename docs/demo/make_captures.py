"""Génère les captures (PNG) de la démo à partir des journaux enregistrés.

    python demo_final.py --silencieux --journaux docs/demo/journaux
    python docs/demo/make_captures.py

Ce sont des rendus d'extraits du journal réel, pas des photos d'écran.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
COLORS = {"[CHANGEMENT]": "#ffb454", "[INVALIDATION]": "#ff7b72", "[EVENEMENT]": "#ffb454",
          "[VALIDATION]": "#7ee787", "[PLAN]": "#79c0ff", "[RECHERCHE]": "#d2a8ff",
          "[DL]": "#56d4dd", "[ML]": "#56d4dd", "[REOUVERTURE]": "#ffb454",
          "[KB]": "#f2cc60", "[RESOLUTION]": "#7ee787", "[PREUVE]": "#f2cc60"}
WIDTH = 104          # caractères par ligne


def excerpt(lines, start, count, keep=None, occurrence=1):
    """`count` lignes retenues à partir de la n-ième ligne contenant `start`."""
    hits = [i for i, line in enumerate(lines) if start in line]
    first = hits[occurrence - 1]
    selected = [l for l in lines[first:] if keep is None or l.startswith(keep)]
    return selected[:count]


def wrap(line):
    out, rest = [], line
    while len(rest) > WIDTH:
        cut = rest.rfind(" ", 0, WIDTH)
        cut = cut if cut > 40 else WIDTH
        out.append(rest[:cut])
        rest = "    " + rest[cut:].lstrip()
    return out + [rest]


def _font():
    for name in ("C:/Windows/Fonts/consola.ttf", "DejaVuSansMono.ttf", "Menlo.ttc"):
        try:
            return ImageFont.truetype(name, 22)
        except OSError:
            continue
    return ImageFont.load_default(22)


def render(lines, path):
    font = _font()
    rows = [(row, line.split(" ")[0]) for line in lines for row in wrap(line)]
    image = Image.new("RGB", (int(font.getlength("m") * WIDTH) + 48, 31 * len(rows) + 40),
                      "#0d1117")
    draw = ImageDraw.Draw(image)
    for i, (row, tag) in enumerate(rows):
        draw.text((24, 20 + 31 * i), row, font=font, fill=COLORS.get(tag, "#e6edf3"))
    image.save(path)


def main():
    read = lambda name: (HERE / "journaux" / name).read_text("utf-8").splitlines()
    full = read("journal_complet.txt")
    b = read("journal_b_deterioration_p1.txt")
    c = read("journal_c_medecin_indisponible.txt")
    shots = {
        "01_predictions_et_logique": excerpt(full, "[ML] ML_Risk(P1", 2)
        + [l for l in full if "[BRIDGE" in l or "[R15]" in l or "[R17]" in l][:5]
        + [l for l in full if l.startswith("[EXIGENCES]")][:3],
        "02_preuve_resolution": excerpt(full, "[PREUVE] pourquoi", 5)
        + excerpt(full, "[RESOLUTION] Requête", 5),
        "03_plan_initial": excerpt(full, "[RECHERCHE] allocation", 12,
                                   keep=("[RECHERCHE] allocation", "[PLAN]", "[PARALLELE]",
                                         "[VALIDATION]")),
        "04_changement_usi": excerpt(full, "[EXEC] AssignDoctor", 14,
                                     keep=("[EXEC]", "[=====]", "[EVENEMENT] {'type': 'resource",
                                           "[KB] retirés", "[CHANGEMENT]", "[INVALIDATION]",
                                           "[RECHERCHE] allocation", "[PLAN]", "[VALIDATION]")),
        "05_deterioration_p1": [l for l in b if "re-inférence" in l or l.startswith(
            ("[REOUVERTURE]", "[PLAN]", "[VALIDATION]"))],
        "06_medecin_indisponible": excerpt(c, "[EVENEMENT]", 9, keep=(
            "[EVENEMENT]", "[CHANGEMENT]", "[INVALIDATION]", "[RECHERCHE] allocation",
            "[PLAN]", "[VALIDATION]")),
    }
    out = HERE / "captures"
    out.mkdir(exist_ok=True)
    for name, lines in shots.items():
        render(lines, out / f"{name}.png")
        print(f"{name}.png : {len(lines)} lignes")


if __name__ == "__main__":
    main()
