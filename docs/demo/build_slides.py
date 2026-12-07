"""Construit docs/demo/diaporama.pptx (nécessite python-pptx et les captures).

    python docs/demo/build_slides.py
"""
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
NAVY, TEAL = RGBColor(0x10, 0x23, 0x3F), RGBColor(0x0F, 0x76, 0x6E)
GREY, WHITE = RGBColor(0x55, 0x60, 0x70), RGBColor(0xFF, 0xFF, 0xFF)
FOOTER = "Simulation pédagogique : aucun diagnostic ni usage médical réel"
SLIDE_W, SLIDE_H = Inches(13.333), Inches(7.5)


def _text(slide, left, top, width, height, lines, size=18, color=NAVY, bold=False):
    frame = slide.shapes.add_textbox(left, top, width, height).text_frame
    frame.word_wrap = True
    for i, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.text, paragraph.space_after = line, Pt(10)
        paragraph.font.size, paragraph.font.bold = Pt(size), bold
        paragraph.font.color.rgb = color
    return frame


def new_slide(deck, title, notes):
    slide = deck.slides.add_slide(deck.slide_layouts[5])          # « Titre seul »
    bar = slide.shapes.add_shape(1, 0, 0, SLIDE_W, Inches(1.15))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    heading = slide.shapes.title
    heading.left, heading.top = Inches(0.5), Inches(0.15)
    heading.width, heading.height = Inches(12.3), Inches(0.85)
    heading.text = title
    heading.text_frame.paragraphs[0].font.size = Pt(28)
    heading.text_frame.paragraphs[0].font.color.rgb = WHITE
    slide.shapes._spTree.append(heading._element)                 # titre au-dessus du bandeau
    _text(slide, Inches(0.5), Inches(7.0), Inches(12.3), Inches(0.35), [FOOTER], 11, GREY)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def bullets(deck, title, items, notes, size=20):
    slide = new_slide(deck, title, notes)
    _text(slide, Inches(0.7), Inches(1.5), Inches(12.0), Inches(5.3),
          [f"•  {item}" for item in items], size)
    return slide


def table(deck, title, rows, widths, notes, size=15, after=None):
    slide = new_slide(deck, title, notes)
    grid = slide.shapes.add_table(len(rows), len(rows[0]), Inches(0.5), Inches(1.45),
                                  Inches(sum(widths)), Inches(0.45 * len(rows))).table
    for j, width in enumerate(widths):
        grid.columns[j].width = Inches(width)
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = grid.cell(i, j)
            cell.text = value
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.font.size, paragraph.font.bold = Pt(size), i == 0
            paragraph.font.color.rgb = WHITE if i == 0 else NAVY
            cell.fill.solid()
            cell.fill.fore_color.rgb = TEAL if i == 0 else RGBColor(
                *((0xF1, 0xF5, 0xF9) if i % 2 else (0xE2, 0xE8, 0xF0)))
    if after:
        _text(slide, Inches(0.5), Inches(5.9), Inches(12.3), Inches(1.0), [after], 17, TEAL, True)
    return slide


def capture(deck, title, image, caption, notes):
    slide = new_slide(deck, title, notes)
    _text(slide, Inches(0.5), Inches(1.3), Inches(12.3), Inches(0.8), [caption], 17, TEAL, True)
    path = HERE / "captures" / image
    with Image.open(path) as picture:
        ratio = picture.height / picture.width
    width, max_height = Inches(12.3), Inches(4.75)
    height = Emu(int(width * ratio))
    if height > max_height:
        height, width = max_height, Emu(int(max_height / ratio))
    slide.shapes.add_picture(str(path), Emu(int((SLIDE_W - width) / 2)), Inches(2.15),
                             width, height)
    return slide


def build(output=HERE / "diaporama.pptx"):
    deck = Presentation()
    deck.slide_width, deck.slide_height = SLIDE_W, SLIDE_H

    cover = deck.slides.add_slide(deck.slide_layouts[6])
    cover.background.fill.solid()
    cover.background.fill.fore_color.rgb = NAVY
    _text(cover, Inches(1), Inches(1.7), Inches(11.3), Inches(2.2),
          ["Agent intelligent pour la gestion des urgences"], 40, WHITE, True)
    _text(cover, Inches(1), Inches(3.9), Inches(11.3), Inches(1.5),
          ["Planification et environnement dynamique (Blocs 5 et 6)",
           "Membre 6 – GL4 Intelligence Artificielle – 2026"], 22, WHITE)
    _text(cover, Inches(1), Inches(6.2), Inches(11.3), Inches(0.6), [FOOTER], 18,
          RGBColor(0xFF, 0xB4, 0x54), True)
    cover.notes_slide.notes_text_frame.text = "0:00 – Rappeler l'avertissement."

    bullets(deck, "Où intervient le Membre 6", [
        "Saisie JSON → faits symboliques (Bloc 1)",
        "ML sur l'état courant, DL sur la série temporelle (Bloc 3)",
        "KB, pont ML/DL, déduction, résolution → exigences (Bloc 2)",
        "Recherche A* : QUI reçoit QUELLE ressource (Bloc 4)",
        "Planification : DANS QUEL ORDRE agir, puis validation (Bloc 5)",
        "Changement → détection → nouveau cycle complet (Bloc 6)",
    ], "Aucun composant ne décide seul.")

    table(deck, "Actions avec préconditions et effets (STRIPS)", [
        ["Action", "Préconditions principales", "Effets principaux"],
        ["AssignDoctor(p,d)", "PatientWaiting(p), Available(d)", "DoctorAssigned, NotAvailable(d)"],
        ["ReserveICUBed(p,b)", "CriticalRisk(p), Available(b)", "PatientAssignedToICU, NotAvailable(b)"],
        ["UrgentEvaluation(p)", "RequiresUrgentEvaluation, HasDoctor", "ReadyForTransfer"],
        ["TransferPatient(p,b)", "BedAssigned, InService(b), ReadyForTransfer", "InBed, Transferred"],
        ["StartMonitoring(p)", "Transferred, HasDoctor", "MonitoringActive ; fin de l'attente"],
        ["ReEvaluate(p)", "MonitoringActive", "ReEvaluated"],
        ["ReleaseResource(p,r)", "r affectée à p", "Available(r) si en service ; soins rouverts (médecin, lit)"],
    ], [2.8, 4.8, 4.7], "Compléments : ReserveBed (lit d'urgence) et AssignRoom.")

    bullets(deck, "Planificateur : progression dans l'espace d'états", [
        "But = l'allocation du Bloc 4, plus évaluation, transfert et surveillance",
        "D'abord libérer les affectations devenues incompatibles",
        "Puis, par priorité décroissante : A*, h = nombre de buts non satisfaits",
        "L'ordre découle des préconditions : pas de transfert avant la réservation",
        "But inatteignable : aucune réservation partielle, précondition bloquante expliquée",
        "Parallélisme : actions sans lien causal ni interférence regroupées par étapes",
    ], "Décomposition par patient : pas d'explosion des entrelacements, pas d'optimum global garanti.")

    capture(deck, "Exemple P1, P2, P3 : allocation, plan et validation", "03_plan_initial.png",
            "12 actions, 5 étapes parallèles. Validateur : rejeu sur une copie de l'état, "
            "précondition par précondition.",
            "Le validateur ne fait pas confiance au planificateur.")

    table(deck, "Recherche et Planification", [
        ["", "Recherche (Bloc 4)", "Planification (Bloc 5)"],
        ["Question", "Qui reçoit quelle ressource ?", "Dans quel ordre agir ?"],
        ["État", "Affectations partielles", "Fluents du monde"],
        ["Ordre des actions", "Arbitraire (créneaux)", "Contraint par les préconditions"],
        ["Solution utile", "La configuration finale", "La séquence elle-même"],
        ["Retraits d'effets", "Aucun", "ReleaseResource libère une ressource"],
        ["Critère", "Coût minimal", "Validité, plan court par patient"],
    ], [2.6, 4.6, 5.1], "Section commune avec le Membre 5.", 17,
          "Permuter deux décisions de recherche donne la même allocation ; permuter transfert "
          "et réservation rend le plan invalide.")

    bullets(deck, "Replanification : ne jamais poursuivre un plan obsolète", [
        "Détecter : la version de l'état a changé",
        "Expliquer : le validateur nomme la précondition devenue fausse",
        "Mettre à jour : KB (maintien de cohérence), ML et DL recalculés",
        "Réparer : les prises en charge intactes sont conservées",
        "Préempter : seulement pour une priorité strictement supérieure",
        "Valider le nouveau plan avant la première action",
    ], "La libération des ressources fait partie du plan.")

    capture(deck, "Bout en bout : des prédictions à la logique", "01_predictions_et_logique.png",
            "ML High, DL Critical : le DL prime ; la KB dérive RequiresICU(P1).",
            "Scores réels des modèles, différents des valeurs illustratives du sujet.")
    capture(deck, "Scénario (a) : P4 arrive et l'USI tombe en panne", "04_changement_usi.png",
            "InService(ICU1) devient faux : 10 actions abandonnées, nouveau plan pour P1 et P4.",
            "P1 et P4 en lit d'urgence : placement dégradé annoncé.")
    capture(deck, "Scénario (b) : P1 se détériore", "05_deterioration_p1.png",
            "DL Medium → High → Critical : les besoins changent, P1 passe de E1 à ICU1.",
            "Mesures t1 à t5 : tableau du sujet.")
    capture(deck, "Scénario (c) : le cardiologue devient indisponible", "06_medecin_indisponible.png",
            "HasDoctor(P1) devient faux : D2 remplace D1 ; au retour de D1, P1 le récupère.",
            "Au retour de D1, D2 libéré sert P2.")

    table(deck, "Résultats d'adaptation", [
        ["Scénario", "Replanifications", "Actions exécutées", "Actions abandonnées", "Plans validés"],
        ["(a) P4 + USI en panne", "1", "16", "10", "2 / 2"],
        ["(b) Détérioration de P1", "2", "19", "0", "3 / 3"],
        ["(c) Médecin indisponible", "2", "19", "9", "3 / 3"],
    ], [3.9, 2.2, 2.2, 2.2, 1.8],
          "Chiffres issus des journaux de docs/demo/journaux.", 18,
          "Tests : panne de l'USI ou du moniteur après 0 à 12 actions, état cohérent dans les 13 cas ; "
          "journaux de (a), (b), (c) identiques d'un processus à l'autre.")

    bullets(deck, "Limites et conclusion", [
        "Plan par patient : pas d'optimum global, pas de durées, exécution simulée séquentielle",
        "Actions supposées réussir ; événements scriptés",
        "Salle d'examen gardée pendant toute la prise en charge",
        "Politique de préemption simplifiée",
        "Données synthétiques ; scores DL calibrés sur la simulation seulement : aucun usage médical réel",
        "Les techniques coopèrent : apprendre, déduire, chercher, planifier, s'adapter",
    ], "Fin à 10:00.")

    deck.save(output)
    print(f"{output.name} : {len(deck.slides)} diapos")


if __name__ == "__main__":
    build()
