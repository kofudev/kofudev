"""Fabrique les images SVG du README (dossier assets/).

    pip install fonttools brotli uharfbuzz
    python outils/visuels.py

GitHub n'exécute aucun script et ne charge aucune ressource externe dans un SVG :
les photos sont donc intégrées, et les textes convertis en tracés (police Archivo).
"""
import base64
import io
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ICI = Path(__file__).parent
SRC = ICI / "sources"
SORTIE = ICI.parent / "assets"
NUIT = "#0C1A4A"


class Police:
    def __init__(self, fichier, graisse, largeur):
        f = instantiateVariableFont(TTFont(SRC / fichier), {"wght": graisse, "wdth": largeur})
        f.flavor = None
        tampon = io.BytesIO()
        f.save(tampon)
        self.glyphes, self.noms = f.getGlyphSet(), f.getGlyphOrder()
        self.em = f["head"].unitsPerEm
        self.cmap = f.getBestCmap()
        self.hb = hb.Font(hb.Face(tampon.getvalue()))

    def tracer(self, texte, x, y, taille, couleur="#fff", ancre="debut", extra=""):
        manque = [c for c in texte if ord(c) not in self.cmap]
        if manque:
            raise ValueError(f"glyphes absents de la police : {manque}")
        b = hb.Buffer()
        b.add_str(texte)
        b.guess_segment_properties()
        hb.shape(self.hb, b)
        k = taille / self.em
        largeur = sum(p.x_advance for p in b.glyph_positions) * k
        if ancre == "milieu":
            x -= largeur / 2
        plume = SVGPathPen(self.glyphes, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for info, pos in zip(b.glyph_infos, b.glyph_positions):
            t = TransformPen(plume, (k, 0, 0, -k, x + pos.x_offset * k, y))
            self.glyphes[self.noms[info.codepoint]].draw(t)
            x += pos.x_advance * k
        return f'<path fill="{couleur}" {extra} d="{plume.getCommands()}"/>'


TITRE = Police("archivo-latin-wdth-italic.woff2", 850, 125)
TEXTE = Police("archivo-latin-wdth-normal.woff2", 560, 100)


def image(nom):
    return "data:image/webp;base64," + base64.b64encode((SRC / nom).read_bytes()).decode()


def fleche(x, y, couleur="#fff", t=20):
    return (f'<path d="M{x} {y}l{t}-{t}M{x + t * .2} {y - t}h{t * .8}v{t * .8}" fill="none" '
            f'stroke="{couleur}" stroke-width="{t * .17:.1f}"/>')


def svg(nom, w, h, titre, corps, style="", rayon=22, defs=""):
    # Les petites images s'empilent sur mobile : marge transparente dessous pour les séparer.
    bas = 6 if w <= 600 else 0
    # L'image reste complète et lisible sans animation.
    if style:
        style = f"<style>@media (prefers-reduced-motion:no-preference){{{style}}}</style>"
    (SORTIE / nom).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h + bas}" width="{w}" height="{h + bas}" role="img">'
        f"<title>{titre}</title>{style}"
        f'<defs><clipPath id="cadre"><rect width="{w}" height="{h}" rx="{rayon}"/></clipPath>{defs}</defs>'
        f'<g clip-path="url(#cadre)">{corps}</g></svg>\n', encoding="utf-8", newline="\n")
    print(f"{nom:20} {(SORTIE / nom).stat().st_size / 1024:6.0f} Ko")


def voile(couleur, debut=.35):
    return (f'<linearGradient id="voile" x2="0" y2="1"><stop offset="{debut}" stop-color="{couleur}" stop-opacity="0"/>'
            f'<stop offset=".8" stop-color="{couleur}" stop-opacity=".88"/>'
            f'<stop offset="1" stop-color="{couleur}" stop-opacity=".96"/></linearGradient>')


# --- En-tête : le contour de KOFU se trace, se remplit, puis s'éteint en boucle ---
def entete():
    duree, x, lettres, style = 9, 116, "", ""
    for i, (c, avance) in enumerate(zip("KOFU", (190, 200, 165, 0))):
        lettres += TITRE.tracer(c, x, 233, 210, extra=f'class="l l{i}" pathLength="100"')
        x += avance
        style += f".l{i}{{animation-delay:{i * .22:.2f}s}}"
    style = ("@keyframes l{0%{stroke-dashoffset:100;fill-opacity:.12;stroke-opacity:1}"
             "22%{stroke-dashoffset:0;fill-opacity:.12}32%,86%{stroke-dashoffset:0;fill-opacity:1;stroke-opacity:1}"
             "94%,to{stroke-dashoffset:0;fill-opacity:.12;stroke-opacity:0}}"
             f".l{{stroke-dasharray:100;animation:l {duree}s ease-in-out infinite backwards}}" + style)
    svg("kofu.svg", 1000, 320, "Kofu",
        '<rect width="1000" height="320" fill="#050818"/><rect width="1000" height="320" fill="url(#lueur)"/>'
        f'<g stroke="#fff" stroke-width="2.5">{lettres}</g>', style,
        defs='<radialGradient id="lueur" cx=".5" cy="1.1" r=".75"><stop stop-color="#1D5CFF" stop-opacity=".55"/>'
             '<stop offset="1" stop-color="#1D5CFF" stop-opacity="0"/></radialGradient>')


# --- Varelia RP : le V du serveur s'allume ------------------------------------
def varelia():
    svg("varelia-rp.svg", 1000, 460, "Varelia RP",
        f'<image href="{image("varelia-rp.webp")}" x="180" y="-32" width="960" height="540"/>'
        '<rect width="1000" height="460" fill="url(#cote)"/>'
        '<ellipse class="v" cx="668" cy="190" rx="250" ry="200" fill="url(#lueur)" opacity=".4"/>'
        + TITRE.tracer("Varelia", 48, 214, 84) + TITRE.tracer("RP", 48, 296, 84, "#06DFFF")
        + TEXTE.tracer("Serveur RP sur Nova-Life", 50, 350, 25)
        + TEXTE.tracer("Record : 80 joueurs connectés", 50, 384, 25, "#B9C9F5")
        + fleche(932, 64, t=24),
        style="@keyframes v{50%{opacity:1}}.v{animation:v 6s ease-in-out infinite}",
        defs='<linearGradient id="cote"><stop offset=".18" stop-color="#02071C"/>'
             '<stop offset=".62" stop-color="#02071C" stop-opacity="0"/></linearGradient>'
             '<radialGradient id="lueur"><stop stop-color="#1D5CFF" stop-opacity=".6"/>'
             '<stop offset="1" stop-color="#1D5CFF" stop-opacity="0"/></radialGradient>')


# --- Cartes de projet ---------------------------------------------------------
def legende(titre, texte, encre="#fff", doux="#E3E6EE"):
    return (TITRE.tracer(titre, 32, 332, 45, encre) + TEXTE.tracer(texte, 33, 369, 25, doux)
            + fleche(546, 52, encre))


def carte_photo(nom, source, titre, texte, fond, plus="", style="", classe=""):
    svg(nom, 600, 400, titre,
        f'<rect width="600" height="400" fill="{fond}"/>'
        f'<image class="{classe}" href="{image(source)}" width="600" height="400"/>{plus}'
        f'<rect width="600" height="400" fill="url(#voile)"/>{legende(titre, texte)}', style, defs=voile(fond))


# Logo de Modly.
MODLY = ("M8.2 4H11.2Q12.2 4 12.7 4.9L16 10.6L19.3 4.9Q19.8 4 20.8 4H28Q30 4 30 6V26Q30 28 28 28H24.5Q22.5 28 22.5 26"
         "V17.2L17.7 25.1Q16 27.6 14.3 25.1L9.5 17.2V26Q9.5 28 7.5 28H4Q2 28 2 26V10.2Q2 9.2 2.7 8.5L6.5 4.7Q7.2 4 8.2 4Z"
         "M7 8.4A1.9 1.9 0 1 0 7 12.2A1.9 1.9 0 1 0 7 8.4Z")


def cartes():
    zoom = "@keyframes z{to{transform:scale(1.07)}}.z{transform-origin:300px 200px;animation:z 14s ease-in-out infinite alternate}"
    carte_photo("modly.svg", "modly.webp", "Modly", "Plugins et mappings Nova-Life", "#0C1A3A",
                f'<path transform="translate(27 22) scale(2.5)" fill="#fff" fill-rule="evenodd" d="{MODLY}"/>', zoom, "z")
    carte_photo("novamesh.svg", "novamesh.webp", "NovaMesh", "Créer un plugin C# avec des blocs", "#15151C")
    carte_photo("valcademy.svg", "valcademy.webp", "Valcademy", "Cours de code gratuits", "#0B0B0D")

    trace = re.search(r"<path[\s\S]*</svg>", (SRC / "trace.svg").read_text("utf-8"))[0].replace("</svg>", "")
    svg("trace.svg", 600, 400, "TRACE",
        '<rect width="600" height="400" fill="#F6F1E9"/>'
        f'<g transform="translate(196 38) scale(.332)" fill="#F47B50" fill-rule="evenodd">{trace}</g>'
        + legende("TRACE", "Suivi du temps passé sur le PC", "#1D1A1F", "#5A5358"))


# --- Technos ------------------------------------------------------------------
STACK = [
    ("dotnet", "C#"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("python", "Python"),
    ("react", "React"), ("nextdotjs", "Next.js"), ("nodedotjs", "Node.js"), ("docker", "Docker"),
]


def technos():
    corps = f'<rect width="1000" height="180" fill="{NUIT}"/>'
    for i, (fichier, nom) in enumerate(STACK):
        cx, y = 90 + i * 117.2, 48
        d = re.search(r'<path d="([^"]+)"', (SRC / "logos" / f"{fichier}.svg").read_text("utf-8"))[1]
        corps += f'<path fill="#fff" transform="translate({cx - 26:.1f} {y}) scale(2.17)" d="{d}"/>'
        corps += TEXTE.tracer(nom, cx, y + 84, 20, "#C9DAFF", "milieu")
    svg("technos.svg", 1000, 180, "Technos", corps)


# --- Contact ------------------------------------------------------------------
def contacts():
    for nom, titre, texte in (
        ("discord.svg", "Discord", "Le plus rapide"),
        ("mail.svg", "Mail", "Pour un projet"),
        ("mot.svg", "Message", "Sans inscription"),
    ):
        svg(nom, 400, 150, titre, f'<rect width="400" height="150" fill="{NUIT}"/>'
            + TITRE.tracer(titre, 28, 78, 40) + TEXTE.tracer(texte, 29, 114, 24, "#C9DAFF")
            + fleche(344, 50))


if __name__ == "__main__":
    entete()
    varelia()
    cartes()
    technos()
    contacts()
