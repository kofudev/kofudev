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


# --- En-tête : KOFU s'écrit au trait, ses touches s'enfoncent, puis le trait repart -
def entete():
    h, e, duree = 170, 23, 8.5  # hauteur entre axes, demi-épaisseur du trait, durée de la boucle (s)
    bas = h + e
    # (décalage, tracés de la lettre, dans l'ordre de l'écriture)
    lettres = [
        (0, [f"M0 {-e}V{bas}", "M156-32L22 104", f"M58 70L158 {bas + 20}"]),
        (222, [f"M52 0H98A52 52 0 0 1 150 52V{h - 52}A52 52 0 0 1 98 {h}H52A52 52 0 0 1 0 {h - 52}V52A52 52 0 0 1 52 0H60"]),
        (450, [f"M0 {bas}V0H136", "M0 88H112"]),
        (645, [f"M0 {-e}V{h - 56}A56 56 0 0 0 56 {h}H89A56 56 0 0 0 145 {h - 56}V{-e}"]),
    ]
    temps = [.38, .24, .24, .75, .5, .22, .62]  # durée de chaque tracé
    style, corps, n, debut = "", {}, 0, .5
    for i, (x, traces) in enumerate(lettres):
        chemins = ""
        for d in traces:
            fin = debut + temps[n]
            part = 6.6 + n * .16
            pc = [f"{100 * t / duree:.2f}%" for t in (debut, fin, part, part + .6)]
            style += (f"@keyframes t{n}{{0%,{pc[0]}{{stroke-dashoffset:103}}{pc[1]},{pc[2]}{{stroke-dashoffset:0}}"
                      f"{pc[3]},to{{stroke-dashoffset:-103}}}}.t{n}{{animation:t{n} {duree}s cubic-bezier(.5,0,.3,1) infinite}}")
            chemins += f'<path class="t{n}" pathLength="100" d="{d}"/>'
            n, debut = n + 1, fin - .04
        corps[i] = (x, chemins)
        # La lettre s'enfonce dans son épaisseur, comme une touche de clavier.
        k = [100 * (4.5 + i * .24 + t) / duree for t in (0, .13, .36)]
        style += (f"@keyframes p{i}{{0%,{k[0]:.2f}%,{k[2]:.2f}%,to{{transform:none}}"
                  f"{k[1]:.2f}%{{transform:translate(12px,14px)}}}}.p{i}{{animation:p{i} {duree}s ease-out infinite}}")
    couches = ""
    for c, (couleur, dx, dy) in enumerate([("#04104F", 16, 18), ("#06DFFF", 8, 9), ("#fff", 0, 0)]):
        groupe = "".join(f'<g class="p{i}">' * (c == 2) + f'<g transform="translate({x})" clip-path="url(#ligne)">{t}</g>' + "</g>" * (c == 2)
                         for i, (x, t) in corps.items())
        couches += (f'<g class="c{c}" transform="translate({122 + dx} {68 + dy}) skewX(-12)" '
                    f'stroke="{couleur}">{groupe}</g>')
        style += f".c{c} path{{animation-delay:{(c - 2) * .13:.2f}s}}"
    svg("kofu.svg", 1000, 324, "Kofu",
        '<rect width="1000" height="324" fill="#0B3BE8"/>'
        f'<g fill="none" stroke-width="{2 * e}" stroke-dasharray="100 110">{couches}</g>',
        style, rayon=20,
        defs=f'<clipPath id="ligne"><rect x="-60" y="{-e}" width="300" height="{h + 2 * e}"/></clipPath>')


# --- Varelia RP : le V du serveur s'allume ------------------------------------
def varelia():
    svg("varelia-rp.svg", 1000, 460, "Varelia RP",
        f'<image href="{image("varelia-rp.webp")}" x="180" y="-32" width="960" height="540"/>'
        '<rect width="1000" height="460" fill="url(#cote)"/>'
        '<ellipse class="v" cx="668" cy="190" rx="250" ry="200" fill="url(#lueur)" opacity=".4"/>'
        + TITRE.tracer("Varelia", 48, 214, 84) + TITRE.tracer("RP", 48, 296, 84, "#06DFFF")
        + TEXTE.tracer("Mon serveur roleplay sur Nova-Life.", 50, 350, 25)
        + TEXTE.tracer("Jusqu’à 47 joueurs en même temps.", 50, 384, 25, "#B9C9F5")
        + fleche(932, 64, t=24),
        style="@keyframes v{50%{opacity:1}}.v{animation:v 6s ease-in-out infinite}",
        defs='<linearGradient id="cote"><stop offset=".18" stop-color="#02071C"/>'
             '<stop offset=".62" stop-color="#02071C" stop-opacity="0"/></linearGradient>'
             '<radialGradient id="lueur"><stop stop-color="#1D5CFF" stop-opacity=".6"/>'
             '<stop offset="1" stop-color="#1D5CFF" stop-opacity="0"/></radialGradient>')


# --- Cartes de projet ---------------------------------------------------------
def legende(titre, texte, encre="#fff", doux="#E3E6EE", lien=True):
    return (TITRE.tracer(titre, 32, 332, 45, encre) + TEXTE.tracer(texte, 33, 369, 25, doux)
            + (fleche(546, 52, encre) if lien else ""))


def carte_photo(nom, source, titre, texte, fond, plus="", style="", classe=""):
    svg(nom, 600, 400, titre,
        f'<rect width="600" height="400" fill="{fond}"/>'
        f'<image class="{classe}" href="{image(source)}" width="600" height="400"/>{plus}'
        f'<rect width="600" height="400" fill="url(#voile)"/>{legende(titre, texte)}', style, defs=voile(fond))


# Logo de Modly, et le premier exemple du README de Falang.
MODLY = ("M8.2 4H11.2Q12.2 4 12.7 4.9L16 10.6L19.3 4.9Q19.8 4 20.8 4H28Q30 4 30 6V26Q30 28 28 28H24.5Q22.5 28 22.5 26"
         "V17.2L17.7 25.1Q16 27.6 14.3 25.1L9.5 17.2V26Q9.5 28 7.5 28H4Q2 28 2 26V10.2Q2 9.2 2.7 8.5L6.5 4.7Q7.2 4 8.2 4Z"
         "M7 8.4A1.9 1.9 0 1 0 7 12.2A1.9 1.9 0 1 0 7 8.4Z")
FALANG = [("command", 34, 66, "#FFC9B8"), ("/soin", 184, 66, "#fff"),
          ("job", 66, 110, "#FFC9B8"), ("\"medecin\"", 126, 110, "#fff"),
          ("price", 66, 154, "#FFC9B8"), ("500", 150, 154, "#fff"),
          ("heal", 66, 198, "#FFC9B8"), ("40", 138, 198, "#fff"),
          ("say", 66, 242, "#FFC9B8"), ("\"Te voilà soigné\"", 126, 242, "#fff")]


def cartes():
    zoom = "@keyframes z{to{transform:scale(1.07)}}.z{transform-origin:300px 200px;animation:z 14s ease-in-out infinite alternate}"
    carte_photo("modly.svg", "modly.webp", "Modly", "Plugins et mappings, faits par les joueurs.", "#0C1A3A",
                f'<path transform="translate(27 22) scale(2.5)" fill="#fff" fill-rule="evenodd" d="{MODLY}"/>', zoom, "z")
    carte_photo("novamesh.svg", "novamesh.webp", "NovaMesh", "Relier des blocs, obtenir un plugin C#.", "#15151C")
    carte_photo("valcademy.svg", "valcademy.webp", "Valcademy", "Apprendre à coder, gratuitement.", "#0B0B0D")

    # Valy, le renard en pixel art de Varelia OS. Le découpage cache un bout d’image parasite à sa gauche.
    svg("varelia-os.svg", 600, 400, "Varelia OS",
        '<rect width="600" height="400" fill="#A9C6FF"/>'
        f'<image class="s" href="{image("valy.webp")}" x="178" y="26" width="244" height="244" style="image-rendering:pixelated;clip-path:polygon(20% 0,100% 0,100% 100%,0 100%,0 54%,20% 54%)"/>'
        + legende("Varelia OS", "Le PC et le téléphone de mon serveur.", "#1B1D3C", "#3A3F6B"),
        "@keyframes s{50%{transform:translateY(-10px)}}.s{animation:s 3.2s ease-in-out infinite}")

    code = "".join(TEXTE.tracer(mot, x, y, 31, c) for mot, x, y, c in FALANG)
    # Chaque ligne est cachée par un volet qui recule lettre par lettre.
    volets, frappe = "", "@keyframes c{50%{opacity:0}}.c{animation:c 1.1s steps(1) infinite}"
    for i, (y, n) in enumerate([(66, 13), (110, 13), (154, 9), (198, 7), (242, 20)]):
        d, f = (3 + i * 8, 3 + i * 8 + n * .38)
        volets += f'<rect class="l{i}" x="30" y="{y - 32}" width="420" height="44" fill="#B8321F" opacity="0"/>'
        frappe += (f"@keyframes l{i}{{0%,{d}%{{opacity:1;transform:none;animation-timing-function:steps({n * 2})}}"
                   f"{f:.1f}%,96%{{opacity:1;transform:scaleX(0)}}96.1%,to{{opacity:1;transform:none}}}}"
                   f".l{i}{{transform-origin:450px 0;animation:l{i} 11s linear infinite}}")
    svg("falang.svg", 600, 400, "Falang",
        f'<rect width="600" height="400" fill="#B8321F"/>{code}'
        '<rect class="c" x="372" y="219" width="4" height="34" fill="#fff"/>' + volets
        + legende("Falang", "Mon langage, pensé pour les IA.", "#fff", "#FFE1D6", lien=False),
        frappe)

    trace = re.search(r"<path[\s\S]*</svg>", (SRC / "trace.svg").read_text("utf-8"))[0].replace("</svg>", "")
    svg("trace.svg", 600, 400, "TRACE",
        '<rect width="600" height="400" fill="#F6F1E9"/>'
        f'<g transform="translate(196 38) scale(.332)" fill="#F47B50" fill-rule="evenodd">{trace}</g>'
        + legende("TRACE", "Ce que ton PC fait de tes journées.", "#1D1A1F", "#5A5358"))


# --- Technos ------------------------------------------------------------------
STACK = [
    ("dotnet", "C#"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("python", "Python"),
    ("rust", "Rust"), ("cplusplus", "C++"), ("openjdk", "Java"), ("lua", "Lua"),
    ("nextdotjs", "Next.js"), ("react", "React"), ("nodedotjs", "Node.js"), ("astro", "Astro"),
    ("tailwindcss", "Tailwind"), ("threedotjs", "Three.js"), ("tauri", "Tauri"), ("electron", "Electron"),
    ("unity", "Unity"), ("unrealengine", "Unreal"), ("godotengine", "Godot"), ("blender", "Blender"),
    ("discord", "discord.js"), ("docker", "Docker"), ("debian", "Debian"), ("cloudflare", "Cloudflare"),
]


def technos():
    corps = '<rect width="1000" height="440" fill="#0A2A9B"/>'
    for i, (fichier, nom) in enumerate(STACK):
        cx, y = 90 + (i % 8) * 117.2, 48 + (i // 8) * 128
        d = re.search(r'<path d="([^"]+)"', (SRC / "logos" / f"{fichier}.svg").read_text("utf-8"))[1]
        corps += f'<path fill="#fff" transform="translate({cx - 26:.1f} {y}) scale(2.17)" d="{d}"/>'
        corps += TEXTE.tracer(nom, cx, y + 84, 20, "#C9DAFF", "milieu")
    svg("technos.svg", 1000, 440, "Technos", corps)


# --- Contact ------------------------------------------------------------------
def contacts():
    for nom, titre, texte, fond, encre in (
        ("discord.svg", "Discord", "Le plus rapide", "#06DFFF", "#04143F"),
        ("mail.svg", "Mail", "Pour un projet", "#0A68EB", "#FFFFFF"),
        ("mot.svg", "Un mot ?", "Sans compte", "#0A1F6B", "#FFFFFF"),
    ):
        svg(nom, 400, 150, titre, f'<rect width="400" height="150" fill="{fond}"/>'
            + TITRE.tracer(titre, 28, 78, 40, encre) + TEXTE.tracer(texte, 29, 114, 24, encre)
            + fleche(344, 50, encre))


if __name__ == "__main__":
    entete()
    varelia()
    cartes()
    technos()
    contacts()
