"""Rapport PDF d'une analyse (BF11) : scores, preuves et limites.

Le PDF est écrit à la main avec les polices standard Helvetica et Courier :
aucune dépendance externe, donc rien à installer et aucun fichier natif.
`generate_report` renvoie les octets du PDF, que l'API peut renvoyer
directement avec le type `application/pdf`.
"""
import zlib
from datetime import date

PAGE_W, PAGE_H, MARGIN, FOOTER = 595, 842, 50, 25
CONTENT_W = PAGE_W - 2 * MARGIN
NAVY, BLACK, GREY, RED = (0.12, 0.23, 0.37), (0, 0, 0), (0.35, 0.37, 0.42), (0.7, 0.1, 0.1)
HEAD_FILL = (0.89, 0.91, 0.95)

# Largeurs des caractères Helvetica (millièmes d'em), octets 32 à 255 (cp1252)
_WIDTHS_N = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556,
    556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722,
    722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722,
    667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556,
    556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500,
    500, 334, 260, 334, 584, 761, 556, 278, 222, 556, 333, 1000, 556, 556, 333, 1000, 667, 333,
    1000, 278, 611, 278, 278, 222, 222, 333, 333, 350, 556, 1000, 333, 1000, 500, 333, 944, 278,
    500, 667, 278, 333, 556, 556, 556, 556, 260, 556, 333, 737, 370, 556, 584, 333, 737, 333,
    400, 584, 333, 333, 333, 556, 537, 278, 333, 333, 365, 556, 834, 834, 834, 611, 667, 667,
    667, 667, 667, 667, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278, 722, 722, 778, 778,
    778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611, 556, 556, 556, 556, 556, 556,
    889, 500, 556, 556, 556, 556, 278, 278, 278, 278, 556, 556, 556, 556, 556, 556, 556, 584,
    611, 556, 556, 556, 556, 500, 556, 500,
)
_WIDTHS_B = (
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556,
    556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722,
    722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778, 667, 778, 722, 667, 611, 722,
    667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611,
    611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556,
    500, 389, 280, 389, 584, 761, 556, 278, 278, 556, 500, 1000, 556, 556, 333, 1000, 667, 333,
    1000, 278, 611, 278, 278, 278, 278, 500, 500, 350, 556, 1000, 333, 1000, 556, 333, 944, 278,
    500, 667, 278, 333, 556, 556, 556, 556, 280, 556, 333, 737, 370, 556, 584, 333, 737, 333,
    400, 584, 333, 333, 333, 611, 556, 278, 333, 333, 365, 556, 834, 834, 834, 611, 722, 722,
    722, 722, 722, 722, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278, 722, 722, 778, 778,
    778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611, 556, 556, 556, 556, 556, 556,
    889, 556, 556, 556, 556, 556, 278, 278, 278, 278, 611, 611, 611, 611, 611, 611, 611, 584,
    611, 611, 611, 611, 611, 556, 611, 556,
)

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
MAX_CODE_LINES = 150
MAX_CELL_CHARS = 600   # une cellule plus longue est tronquée : une ligne ne doit pas dépasser une page


def _val(x):
    return getattr(x, "value", x)


def _clean(text):
    """Texte sûr pour la police : tabulations remplacées, caractères de contrôle retirés."""
    text = str(text).replace("\t", "    ").replace("\r", "")
    return "".join(c for c in text if c == "\n" or ord(c) >= 32)


def _shorten(text):
    """Tronque un texte de cellule trop long, en le signalant par des points de suspension."""
    text = str(text)
    if len(text) <= MAX_CELL_CHARS:
        return text
    return text[:MAX_CELL_CHARS - 1].rstrip() + "…"


def _date_text(generated_at):
    """Date affichée : chaîne déjà formatée, ou objet date formaté en jj/mm/aaaa."""
    if generated_at is None:
        generated_at = date.today()
    if hasattr(generated_at, "strftime"):
        return generated_at.strftime("%d/%m/%Y")
    return str(generated_at)


def _escape(text):
    raw = text.encode("cp1252", "replace")
    return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _width(text, font, size):
    if font == "m":
        return 0.6 * size * len(text)
    table = _WIDTHS_B if font == "b" else _WIDTHS_N
    total = 0
    for byte in text.encode("cp1252", "replace"):
        total += table[byte - 32] if 32 <= byte <= 255 else 556
    return total * size / 1000.0


def _split_long_word(word, font, size, width):
    parts, current = [], ""
    for ch in word:
        if current and _width(current + ch, font, size) > width:
            parts.append(current)
            current = ""
        current += ch
    return parts + [current]


def _wrap(text, font, size, width):
    """Découpe un texte en lignes qui tiennent dans `width` points."""
    lines = []
    for paragraph in _clean(text).split("\n"):
        if font == "m":
            lines.extend(_split_long_word(paragraph, font, size, width))
            continue
        current = ""
        for word in paragraph.split(" "):
            for piece in _split_long_word(word, font, size, width):
                trial = (current + " " + piece) if current else piece
                if current and _width(trial, font, size) > width:
                    lines.append(current)
                    current = piece
                else:
                    current = trial
        lines.append(current)
    return lines


def _num(x, digits=1):
    return f"{x:.{digits}f}".replace(".", ",")


class _Doc:
    """Mise en page minimale : texte, titres, listes, tableaux et sauts de page."""

    FONT_NAMES = {"n": "F1", "b": "F2", "m": "F3"}  # noqa: RUF012

    def __init__(self):
        self.pages = []
        self.y = 0
        self._new_page()

    def _new_page(self):
        self.pages.append([])
        self.y = PAGE_H - MARGIN

    def _emit(self, command):
        self.pages[-1].append(command)

    def ensure(self, height):
        """Passe à une nouvelle page si `height` points ne tiennent plus."""
        if self.y - height < MARGIN + FOOTER:
            self._new_page()
            return True
        return False

    def put(self, x, y, text, font="n", size=10, color=BLACK):
        """Écrit un texte à une position donnée."""
        self._emit(b"BT /%b %g Tf %g %g %g rg %g %g Td (%b) Tj ET" % (
            self.FONT_NAMES[font].encode(), size, *color, x, y, _escape(text)))

    def rule(self, y, color=GREY):
        """Trace un filet horizontal."""
        self._emit(b"%g %g %g RG 0.6 w %g %g m %g %g l S" % (
            *color, MARGIN, y, PAGE_W - MARGIN, y))

    def lines(self, lines, font="n", size=10, indent=0, color=BLACK, bold_first=False):
        """Écrit des lignes de texte à la suite, avec saut de page si besoin."""
        leading = size * 1.3
        for i, line in enumerate(lines):
            self.ensure(leading)
            self.y -= leading
            self.put(MARGIN + indent, self.y, line,
                     "b" if (bold_first and i == 0) else font, size, color)

    def paragraph(self, text, font="n", size=10, indent=0, color=BLACK, after=4):
        """Écrit un paragraphe en le découpant à la largeur de la page."""
        self.lines(_wrap(text, font, size, CONTENT_W - indent), font, size, indent, color)
        self.y -= after

    def heading(self, text):
        """Écrit un titre de section souligné."""
        self.ensure(50)
        self.y -= 14
        self.lines([text], "b", 13, color=NAVY)
        self.rule(self.y - 3)
        self.y -= 8

    def bullet(self, text, color=BLACK):
        """Écrit un élément de liste à puce."""
        wrapped = _wrap(text, "n", 10, CONTENT_W - 14)
        self.ensure(13 * min(len(wrapped), 3))
        first = True
        for line in wrapped:
            self.lines([line], "n", 10, indent=14, color=color)
            if first:
                self.put(MARGIN + 2, self.y, "•", "n", 10, color)
                first = False
        self.y -= 3

    def table(self, headers, rows, widths):
        """Tableau à colonnes fixes ; l'en-tête est répété à chaque page."""
        self._table_row(headers, widths, header=True)
        for row in rows:
            self._table_row(row, widths, header=False, repeat=(headers, widths))

    def _table_row(self, cells, widths, header, repeat=None):
        size, leading, pad = 9, 11.5, 4
        font = "b" if header else "n"
        wrapped = [_wrap(_shorten(c), font, size, w - 2 * pad) for c, w in zip(cells, widths)]
        height = max(len(w) for w in wrapped) * leading + 2 * pad
        if self.ensure(height) and repeat:
            self._table_row(repeat[0], repeat[1], header=True)
        top = self.y
        if header:
            self._emit(b"%g %g %g rg %g %g %g %g re f" % (*HEAD_FILL, MARGIN, top - height, sum(widths), height))
        x = MARGIN
        for lines, w in zip(wrapped, widths):
            self._table_cell(lines, x, top, w, height, font, (size, leading, pad), header)
            x += w
        self.y = top - height

    def _table_cell(self, lines, x, top, w, height, font, dims, header):
        size, leading, pad = dims
        self._emit(b"0.6 0.65 0.72 RG 0.5 w %g %g %g %g re S" % (x, top - height, w, height))
        for i, line in enumerate(lines):
            self.put(x + pad, top - pad - size - i * leading + 1, line,
                     font, size, NAVY if header else BLACK)


def _assemble(pages, title):
    """Construit le fichier PDF (objets, table des références, fin de fichier)."""
    total = len(pages)
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", None]
    for name in ("Helvetica", "Helvetica-Bold", "Courier"):
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /%b /Encoding /WinAnsiEncoding >>" % name.encode())
    kids = []
    for number, commands in enumerate(pages, start=1):
        footer = b"BT /F1 8 Tf 0.35 0.37 0.42 rg %g 30 Td (%b) Tj ET" % (
            PAGE_W - MARGIN - 60, _escape(f"Page {number} / {total}"))
        data = zlib.compress(b"\n".join(commands + [footer]))
        page_id, content_id = len(objects) + 1, len(objects) + 2
        kids.append(b"%d 0 R" % page_id)
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
                       b"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> >>"
                       % (PAGE_W, PAGE_H, content_id))
        objects.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n%b\nendstream" % (len(data), data))
    objects[1] = b"<< /Type /Pages /Kids [%b] /Count %d >>" % (b" ".join(kids), total)
    objects.append(b"<< /Title (%b) /Producer (CodeLieDetector) >>" % _escape(title))
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%b\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1, len(objects), xref)
    return bytes(out)


# ------------------------------------------------------------------ sections

def _summary(doc, score):
    doc.heading("1. Résultat")
    if score.trust_score is None:
        doc.paragraph("Trust Score : Insufficient evidence", "b", 12, color=RED)
        doc.paragraph(f"La Verification Coverage ({_num(score.coverage)} %) est inférieure à 50 % : "
                      "le Trust Score n'est pas affiché.")
    else:
        doc.paragraph(f"Trust Score : {_num(score.trust_score)} / 100", "b", 12)
    doc.paragraph(f"Verification Coverage : {_num(score.coverage)} %", "b", 12)
    if score.capped:
        before = score.score_before_cap
        note = f" (score avant plafond : {_num(before)})" if before is not None and before > 30 else ""
        doc.paragraph(f"Plafond de 30 appliqué : {score.cap_reason}{note}.", color=RED)
    for alert in score.alerts:
        doc.bullet("Alerte : " + alert, RED)


def _criteria(doc, score):
    doc.heading("2. Détail par critère")
    rows = []
    for c in score.criteria:
        note = "non évalué" if c.score is None else _num(c.score)
        rows.append([c.label, str(c.weight), note, f"{round(c.verified * 100)} %", c.detail])
    doc.table(["Critère", "Poids", "Note /100", "Vérifié", "Détail"], rows, [80, 38, 58, 44, 275])
    doc.y -= 6


def _modules(doc, results):
    doc.heading("3. État des modules")
    rows = [[m.module, str(_val(m.status)), m.error or "", str(len(m.evidences))] for m in results]
    doc.table(["Module", "Statut", "Remarque", "Preuves"], rows, [85, 90, 250, 70])
    doc.y -= 6


def _evidence_fields(e):
    fields = (("Entrée", e.input, "m"), ("Attendu", e.expected, "n"), ("Obtenu", e.actual, "n"),
              ("Reproduire", e.command, "m"), ("Correctif proposé", e.fix, "n"),
              ("Statut", _val(e.status), "n"))
    return [(label, value, font) for label, value, font in fields if value]


def _evidence_block(doc, module, e):
    fields = _evidence_fields(e)
    size = {"n": 9, "m": 8}
    height = 14 + sum(len(_wrap(v, f, size[f], CONTENT_W - 24)) * 11.7 + 10 for _, v, f in fields)
    doc.ensure(min(height, 400))
    where = f" (ligne {e.line})" if e.line else ""
    doc.lines([f"[{_val(e.severity)}] {e.type}{where} - module {module.module}"], "b", 10)
    for label, value, font in fields:
        doc.lines([label + " :"], "n", 9, indent=12, color=GREY)
        doc.lines(_wrap(value, font, size[font], CONTENT_W - 24), font, size[font], indent=24)
    doc.y -= 8


def _evidences(doc, results):
    doc.heading("4. Preuves")
    found = [(m, e) for m in results for e in m.evidences]
    if not found:
        doc.paragraph("Aucune preuve de défaut n'a été produite par les modules évalués.")
        return
    found.sort(key=lambda pair: SEVERITY_ORDER.get(_val(pair[1].severity), 9))
    for module, evidence in found:
        _evidence_block(doc, module, evidence)


def _limits(doc, score, results):
    doc.heading("5. Limites")
    for text in (
        ("Le Trust Score ne mesure que les critères évalués ; la Verification Coverage indique "
        "la part réellement vérifiée. Un critère non évalué n'est jamais compté comme un zéro."),
        "Les poids (35, 20, 20, 15, 10) et les seuils sont des hypothèses de travail.",
        ("Les résultats dépendent des tests fournis : sans exigence ni propriétés, la logique "
        "métier ne peut pas être vérifiée."),
        "L'existence d'un paquet sur PyPI ne prouve ni sa sécurité ni son authenticité.",
        "Docker seul n'est pas une isolation complète pour du code non fiable.",
        "L'outil évalue la fiabilité du code, pas son auteur (IA ou humain).",
        ("Dans ce PDF, les caractères hors de l'alphabet latin étendu (emoji, alphabets non "
        "latins) sont remplacés par un point d'interrogation, et un texte de plus de "
        f"{MAX_CELL_CHARS} caractères dans un tableau est tronqué."),
    ):
        doc.bullet(text)
    for c in score.criteria:
        if not c.evaluated:
            doc.bullet(f"{c.label} (poids {c.weight}) : {c.detail}")
    for m in results:
        if _val(m.status) == "FAILED":
            doc.bullet(f"Module « {m.module} » en échec : {m.error or 'erreur inconnue'}")


def _annex(doc, requirement, code):
    if requirement.strip():
        doc.heading("6. Exigence soumise")
        doc.paragraph(requirement)
    if code.strip():
        doc.heading("Annexe : code analysé")
        source = code.splitlines()
        for number, line in enumerate(source[:MAX_CODE_LINES], start=1):
            doc.lines(_wrap(f"{number:3d}  {line}", "m", 8, CONTENT_W), "m", 8)
        if len(source) > MAX_CODE_LINES:
            doc.paragraph(f"... {len(source) - MAX_CODE_LINES} ligne(s) non affichée(s).", color=GREY)


def generate_report(results, score, code="", requirement="", generated_at=None):
    """Renvoie le rapport PDF d'une analyse (octets).

    `results` est la liste des `ModuleResult`, `score` le `ScoreResult` de
    `compute_score`. `code` et `requirement` sont ajoutés en annexe s'ils sont
    fournis. `generated_at` fixe la date affichée : une chaîne déjà formatée (par exemple
    "17/12/2026") ou un objet date, affiché en jj/mm/aaaa ; par défaut, aujourd'hui.
    """
    doc = _Doc()
    doc.lines(["Rapport d'analyse CodeLieDetector"], "b", 20, color=NAVY)
    doc.y -= 4
    doc.paragraph("Évaluation de la fiabilité d'un code Python à partir de preuves reproductibles. "
                  f"Généré le {_date_text(generated_at)}.", color=GREY)
    _summary(doc, score)
    _criteria(doc, score)
    _modules(doc, results)
    _evidences(doc, results)
    _limits(doc, score, results)
    _annex(doc, requirement, code)
    return _assemble(doc.pages, "Rapport d'analyse CodeLieDetector")