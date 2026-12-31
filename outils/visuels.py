"""Fabrique les images SVG du README (dossier assets/).

    pip install fonttools brotli uharfbuzz pillow
    python outils/visuels.py

Les papillons viennent de outils/papillons.py.

GitHub n'exécute aucun script et ne charge aucune ressource externe dans un SVG :
les photos sont donc intégrées, et les textes convertis en tracés (polices Alegreya SC et Archivo).
"""
import base64
import io
import random
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image

ICI = Path(__file__).parent
SRC = ICI / "sources"
SORTIE = ICI.parent / "assets"
NOIR, ROSE, GRIS = "#08080A", "#FFD9E2", "#B9B9C2"


class Police:
    def __init__(self, fichier, **axes):
        f = TTFont(SRC / fichier)
        if axes:
            f = instantiateVariableFont(f, axes)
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


TITRE = Police("alegreya-sc-bold.ttf")
TEXTE = Police("archivo-latin-wdth-normal.woff2", wght=560, wdth=100)


def image(nom, gris=True):
    octets = (SRC / nom).read_bytes()
    if gris:
        tampon = io.BytesIO()
        Image.open(io.BytesIO(octets)).convert("L").save(tampon, "WEBP", quality=80)
        octets = tampon.getvalue()
    return "data:image/webp;base64," + base64.b64encode(octets).decode()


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
        f'<g clip-path="url(#cadre)">{corps}</g>'
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{rayon - 1}" fill="none" stroke="#fff" stroke-opacity=".16" stroke-width="2"/></svg>\n', encoding="utf-8", newline="\n")
    print(f"{nom:20} {(SORTIE / nom).stat().st_size / 1024:6.0f} Ko")


VOILE = (f'<linearGradient id="voile" x2="0" y2="1"><stop offset=".3" stop-color="{NOIR}" stop-opacity="0"/>'
         f'<stop offset=".8" stop-color="{NOIR}" stop-opacity=".9"/><stop offset="1" stop-color="{NOIR}"/></linearGradient>')
HALO = ('<radialGradient id="halo"><stop stop-color="#fff" stop-opacity=".55"/><stop offset=".35" stop-color="#fff" stop-opacity=".16"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>')
SCINTILLE = ("@keyframes e{50%{opacity:.25}}.e{animation:e 4s ease-in-out infinite}"
             ".e1{animation-duration:5.5s;animation-delay:-2s}.e2{animation-duration:7s;animation-delay:-4s}")


def ciel(graine, w, h, perles, etoiles, vide):
    """Perles noires à halo blanc et étoiles à quatre branches, comme sur le profil Discord.

    vide : zone (x0, y0, x1, y1) sans perle, pour ne pas tacher le texte.
    """
    r, out = random.Random(graine), ""
    for i in range(perles):
        x, y, t = r.uniform(10, w - 10), r.uniform(10, h - 10), r.uniform(1.6, 4.6)
        if vide[0] < x < vide[2] and vide[1] < y < vide[3]:
            continue
        out += (f'<g class="e e{i % 3}"><circle cx="{x:.0f}" cy="{y:.0f}" r="{t * 4.5:.1f}" fill="url(#halo)"/>'
                f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{t:.1f}"/></g>')
    for i, (x, y, t) in enumerate(etoiles):
        c = t * .05
        out += (f'<g class="e e{i % 3}" transform="translate({x} {y})"><circle r="{t * .8:.0f}" fill="url(#halo)"/><circle r="{t * .4:.0f}" fill="url(#halo)"/>'
                f'<path stroke="#fff" stroke-width="2.4" paint-order="stroke" d="M0-{t}Q{c:.1f}-{c:.1f} {t * .8:.1f} 0Q{c:.1f} {c:.1f} 0 {t}Q-{c:.1f} {c:.1f}-{t * .8:.1f} 0Q-{c:.1f}-{c:.1f} 0-{t}Z"/></g>')
    return out


VOL = ".anime{visibility:visible}.fixe{visibility:hidden}"


def papillons(*noms):
    """Définitions ; l'image fixe remplace l'animation si le visiteur réduit les mouvements."""
    cadre = 'x="-50" y="-50" width="100" height="100"'
    return "".join(f'<g id="{n}"><image class="fixe" href="{image(f"papillon-{n}.webp", gris=False)}" {cadre}/>'
                   f'<image class="anime" visibility="hidden" href="{image(f"papillon-{n}-anime.webp", gris=False)}" {cadre}/></g>' for n in noms)


def papillon(nom, x, y, t, miroir=1, trajet=""):
    return (f'<g class="{trajet}"><use href="#{nom}" '
            f'transform="translate({x} {y}) scale({miroir * t / 100} {t / 100})"/></g>')


# --- En-tête : la bannière et le pseudo du profil Discord ------------------------
# Lettres dessinées à la main, ligne de base à 0.
PSEUDO = [
    "M0-122L30-154V-54L62-98L80-95L50-58L88-10L98 0H68L30-46V0H0Z",
    "M140-102C170-102 189-82 189-51C189-18 168 4 138 4C108 4 90-17 90-47C90-80 110-102 140-102Z"
    "M137-90C122-90 117-72 117-52C117-26 126-8 142-8C157-8 162-26 162-46C162-72 153-90 137-90Z",
    "M206-98C206-140 222-160 250-160C268-160 281-149 280-130L262-116C263-134 257-147 247-147C235-147 231-130 231-98H270L262-84H231V-8"
    "C231 14 216 24 197 40C204 22 206 8 206-10V-84H190L197-98Z",
    "M280-97L306-102V-34C306-17 313-10 324-10C334-10 341-15 346-22V-97L372-102V-14L380 0H348L346-10C337-1 326 4 314 4C292 4 280-9 280-32Z",
]
COEUR = "M480-14C445-43 426-64 426-88C426-107 438-117 452-117C466-117 476-107 480-94C484-107 494-117 508-117C522-117 534-107 534-88C534-64 515-43 480-14Z"


def entete():
    lettres = "".join(f'<path class="l l{i}" pathLength="100" d="{d}"/>' for i, d in enumerate(PSEUDO))
    style = ("@keyframes l{0%{stroke-dashoffset:100;fill-opacity:.12;stroke-opacity:1}"
             "20%{stroke-dashoffset:0;fill-opacity:.12}30%,90%{stroke-dashoffset:0;fill-opacity:1;stroke-opacity:1}"
             "97%,to{stroke-dashoffset:0;fill-opacity:.12;stroke-opacity:0}}"
             ".l{stroke-dasharray:100;animation:l 10s ease-in-out infinite backwards}"
             + "".join(f".l{i}{{animation-delay:{i * .22:.2f}s}}" for i in range(4))
             + "@keyframes h{50%{transform:scale(1.1)}}.h{transform-origin:480px -66px;animation:h 1.8s ease-in-out infinite}"
             # Un papillon traverse le visage en montant, l'autre voltige sur place.
             "@keyframes v{0%{transform:translate(170px,230px);opacity:0}8%{opacity:1}25%{transform:translate(20px,95px)}"
             "42%{transform:translate(-150px,120px)}60%{transform:translate(-330px,10px)}78%{transform:translate(-470px,-40px);opacity:1}"
             "92%,to{transform:translate(-640px,-150px);opacity:0}}.v{animation:v 13s ease-in-out infinite}"
             "@keyframes w{25%{transform:translate(16px,-20px)}50%{transform:translate(-8px,-34px)}75%{transform:translate(-20px,-10px)}}"
             ".w{animation:w 7s ease-in-out infinite}.w1{animation-duration:5.4s;animation-delay:-2s}.w2{animation-duration:8.6s;animation-delay:-5s}" + VOL + SCINTILLE)
    svg("kofu.svg", 1000, 460, "kofu", f'<rect width="1000" height="460" fill="{NOIR}"/>'
        f'<image href="{image("yeux.webp")}" width="1000" height="354"/>'
        f'<image class="anime" visibility="hidden" href="{image("yeux-anime.webp", gris=False)}" width="1000" height="354"/>'
        '<rect width="1000" height="460" fill="url(#fondu)"/>'
        + ciel("kofu", 1000, 460, 34, [(822, 362, 34), (905, 300, 16), (196, 428, 15), (640, 430, 14)], (0, 0, 1000, 260))
        + '<ellipse cx="500" cy="345" rx="360" ry="110" fill="url(#ombre)"/>'
        f'<g transform="translate(226 392) scale(1.03)" fill="{ROSE}" stroke="{ROSE}" stroke-width="1.6" stroke-linejoin="round">{lettres}'
        f'<path class="h" fill="none" stroke-width="12" d="{COEUR}"/></g>'
        + papillon("pose", 134, 318, 290) + papillon("loin", 906, 384, 130, trajet="w")
        + papillon("vol", 752, 418, 74, trajet="w w1") + papillon("loin", 52, 420, 66, -1, trajet="w w2")
        + papillon("vol", 958, 306, 84, -1, trajet="w w1") + papillon("vol", 800, 170, 160, trajet="v"),
        style, defs=HALO + papillons("pose", "vol", "loin") +
        f'<linearGradient id="fondu" x2="0" y2="1"><stop offset=".28" stop-color="{NOIR}" stop-opacity="0"/><stop offset=".66" stop-color="{NOIR}" stop-opacity=".94"/><stop offset=".77" stop-color="{NOIR}"/></linearGradient>'
        f'<radialGradient id="ombre"><stop offset=".3" stop-color="{NOIR}" stop-opacity=".85"/><stop offset="1" stop-color="{NOIR}" stop-opacity="0"/></radialGradient>')


# --- Cartes de projet -------------------------------------------------------------
def varelia():
    svg("varelia-rp.svg", 1000, 460, "Varelia RP",
        f'<rect width="1000" height="460" fill="{NOIR}"/>'
        f'<image href="{image("varelia-rp.webp")}" x="180" y="-32" width="960" height="540"/>'
        '<rect width="1000" height="460" fill="url(#cote)"/>'
        '<ellipse class="v" cx="668" cy="190" rx="250" ry="200" fill="url(#halo)" opacity=".35"/>'
        + ciel("varelia", 1000, 460, 26, [(430, 96, 30), (560, 380, 18), (90, 80, 16), (880, 250, 20)], (30, 215, 590, 420))
        + TITRE.tracer("Varelia RP", 48, 312, 104, ROSE)
        + TEXTE.tracer("Serveur RP sur Nova-Life", 51, 360, 26)
        + TEXTE.tracer("Record : 80 joueurs connectés", 51, 396, 26, GRIS) + fleche(932, 64, t=24)
        + papillon("loin", 782, 150, 150),
        "@keyframes v{50%{opacity:.7}}.v{animation:v 6s ease-in-out infinite}" + VOL + SCINTILLE,
        defs=HALO + papillons("loin") + f'<linearGradient id="cote"><stop offset=".18" stop-color="{NOIR}"/>'
                    f'<stop offset=".68" stop-color="{NOIR}" stop-opacity="0"/></linearGradient>')


def carte(nom, titre, texte, dessin, etoiles, vide=(20, 270, 460, 390)):
    svg(nom, 600, 400, titre, f'<rect width="600" height="400" fill="{NOIR}"/>{dessin}'
        '<rect width="600" height="400" fill="url(#voile)"/>' + ciel(titre, 600, 400, 14, etoiles, vide)
        + TITRE.tracer(titre, 32, 334, 60, ROSE) + TEXTE.tracer(texte, 34, 370, 25, "#E6E6EA") + fleche(546, 52),
        SCINTILLE, defs=HALO + VOILE)


# Logo de Modly.
MODLY = ("M8.2 4H11.2Q12.2 4 12.7 4.9L16 10.6L19.3 4.9Q19.8 4 20.8 4H28Q30 4 30 6V26Q30 28 28 28H24.5Q22.5 28 22.5 26"
         "V17.2L17.7 25.1Q16 27.6 14.3 25.1L9.5 17.2V26Q9.5 28 7.5 28H4Q2 28 2 26V10.2Q2 9.2 2.7 8.5L6.5 4.7Q7.2 4 8.2 4Z"
         "M7 8.4A1.9 1.9 0 1 0 7 12.2A1.9 1.9 0 1 0 7 8.4Z")


def cartes():
    def photo(source):
        return f'<image href="{image(source)}" width="600" height="400"/>'

    carte("modly.svg", "Modly", "Plugins et mappings Nova-Life",
          photo("modly.webp") + f'<path transform="translate(27 22) scale(2.5)" fill="#fff" fill-rule="evenodd" d="{MODLY}"/>',
          [(470, 290, 24), (150, 150, 14)])
    carte("novamesh.svg", "NovaMesh", "Créer un plugin C# avec des blocs", photo("novamesh.webp"), [(110, 250, 22), (500, 330, 16)])
    carte("valcademy.svg", "Valcademy", "Cours de code gratuits", photo("valcademy.webp"), [(90, 70, 22), (520, 300, 18)])
    trace = re.search(r"<path[\s\S]*</svg>", (SRC / "trace.svg").read_text("utf-8"))[0].replace("</svg>", "")
    carte("trace.svg", "TRACE", "Suivi du temps passé sur le PC",
          f'<g transform="translate(196 38) scale(.332)" fill="#fff" fill-rule="evenodd">{trace}</g>', [(120, 130, 26), (490, 210, 18)], (20, 20, 460, 390))


# --- Technos ------------------------------------------------------------------
STACK = [
    ("dotnet", "C#"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("python", "Python"),
    ("react", "React"), ("nextdotjs", "Next.js"), ("nodedotjs", "Node.js"), ("docker", "Docker"),
]


def technos():
    corps = f'<rect width="1000" height="180" fill="{NOIR}"/>' + ciel("technos", 1000, 180, 16, [(30, 36, 14), (968, 142, 16)], (40, 24, 960, 156))
    for i, (fichier, nom) in enumerate(STACK):
        cx, y = 90 + i * 117.2, 48
        d = re.search(r'<path d="([^"]+)"', (SRC / "logos" / f"{fichier}.svg").read_text("utf-8"))[1]
        corps += f'<path fill="#fff" transform="translate({cx - 26:.1f} {y}) scale(2.17)" d="{d}"/>'
        corps += TEXTE.tracer(nom, cx, y + 84, 20, GRIS, "milieu")
    svg("technos.svg", 1000, 180, "Technos", corps, SCINTILLE, defs=HALO)


# --- Contact ------------------------------------------------------------------
def contacts():
    for nom, titre, texte in (
        ("discord.svg", "Discord", "Le plus rapide"),
        ("mail.svg", "Mail", "Pour un projet"),
        ("mot.svg", "Message", "Sans inscription"),
    ):
        svg(nom, 400, 150, titre, f'<rect width="400" height="150" fill="{NOIR}"/>' + ciel(titre, 400, 150, 7, [(300, 100, 18)], (0, 24, 270, 135))
            + TITRE.tracer(titre, 28, 80, 50, ROSE) + TEXTE.tracer(texte, 30, 116, 24, "#E6E6EA")
            + fleche(344, 50), SCINTILLE, defs=HALO)


if __name__ == "__main__":
    entete()
    varelia()
    cartes()
    technos()
    contacts()
