"""Navigateurs et appareils des essais de bout en bout (NF-04, NF-06), chargés par ``conftest.py``.

Chaque profil reprend la taille d'écran, la densité, le tactile et l'agent utilisateur d'un appareil :
WebKit est le moteur de Safari (sur iPhone, tous les navigateurs l'utilisent), Chromium celui de Chrome
sur Android, Gecko celui de Firefox. « chrome-bureau » lance le vrai Google Chrome du poste.

Moteurs à installer une fois (téléchargement officiel de Playwright, environ 1 Go) :
    python -m playwright install webkit firefox chromium
Un moteur absent fait sauter ses essais, sans les faire échouer.
"""

import os

import pytest

MOT_DE_PASSE_DEMO = "demo-essai-2026"
BUREAU = {"viewport": {"width": 1440, "height": 900}}

# nom : (moteur, appareil Playwright ou options, mobile)
PROFILS = {
    "iphone-safari": ("webkit", "iPhone 17", True),
    "android-chrome": ("chromium", "Pixel 7", True),
    "petit-android": ("chromium", "Galaxy S8", True),  # 360 px : la largeur la plus courante sur le terrain
    "firefox-mobile": ("firefox", {"viewport": {"width": 390, "height": 844}, "has_touch": True}, True),
    "safari-bureau": ("webkit", BUREAU, False),
    "firefox-bureau": ("firefox", BUREAU, False),
    "chrome-bureau": ("chrome", BUREAU, False),
}
MOBILES = [nom for nom, (_, _, mobile) in PROFILS.items() if mobile]
BUREAUX = [nom for nom, (_, _, mobile) in PROFILS.items() if not mobile]


@pytest.fixture(scope="session")
def moteurs():
    """Lance chaque moteur à la première demande et le garde pour toute la session d'essais."""
    sync_api = pytest.importorskip("playwright.sync_api")
    os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")  # Playwright tourne dans le fil des tests
    with sync_api.sync_playwright() as p:
        lances = {}

        def lancer(moteur):
            if moteur not in lances:
                essais = {
                    "chrome": [(p.chromium, {"channel": "chrome"})],
                    # Le Firefox de Playwright, sinon le Firefox installé (/Applications/Firefox.app, protocole BiDi) :
                    # la version 159 de Playwright ne démarre pas sur macOS 27 (« Could not find profile folder »).
                    "firefox": [(p.firefox, {}), (p.firefox, {"channel": "moz-firefox"})],
                }.get(moteur, [(getattr(p, moteur, None), {})])
                for type_navigateur, options in essais:
                    try:
                        lances[moteur] = type_navigateur.launch(**options)
                        break
                    except Exception as erreur:  # moteur pas installé ou pas lancé sur ce poste
                        lances[moteur] = erreur
            if isinstance(lances[moteur], Exception):
                pytest.skip(f"{moteur} indisponible : {str(lances[moteur]).splitlines()[0]}")
            return lances[moteur]

        yield p, lancer
        for navigateur in lances.values():
            if not isinstance(navigateur, Exception):
                navigateur.close()


@pytest.fixture
def ouvrir(moteurs):
    """``ouvrir("iphone-safari")`` : nouveau contexte (cookies, cache, service worker vierges) pour ce profil."""
    p, lancer = moteurs
    contextes = []

    def ouvrir(nom, **options):
        moteur, appareil, _ = PROFILS[nom]
        reglages = dict(p.devices[appareil]) if isinstance(appareil, str) else dict(appareil)
        reglages.pop("default_browser_type", None)
        reglages.update(locale="fr-FR", timezone_id="Africa/Abidjan", service_workers="allow")
        reglages.update(options)
        contexte = lancer(moteur).new_context(**reglages)
        contexte.set_default_timeout(20_000)
        contextes.append(contexte)
        return contexte

    yield ouvrir
    for contexte in contextes:
        contexte.close()


class Surveillance:
    """Relève tout ce qui cloche pendant la visite d'une page : erreur JS, console, ressource en échec."""

    def __init__(self, page):
        self.erreurs = []
        page.on("pageerror", lambda e: self.erreurs.append(f"JS : {e}"))
        page.on("console", lambda m: m.type == "error" and self.erreurs.append(f"console : {m.text}"))
        page.on("requestfailed", lambda r: self.erreurs.append(f"échec : {r.url} ({r.failure})"))
        page.on("response", lambda r: r.status >= 400 and self.erreurs.append(f"{r.status} : {r.url}"))

    def relever(self):
        erreurs, self.erreurs[:] = list(self.erreurs), []
        return erreurs


def connecter(page, base, identifiant, arrivee):
    """Connexion par le formulaire, comme un utilisateur ; attend la page d'arrivée du rôle."""
    page.goto(f"{base}/")
    page.fill("#identifiant", identifiant)
    page.fill("#motdepasse", MOT_DE_PASSE_DEMO)
    page.click("button[type=submit]")
    page.wait_for_url(f"{base}{arrivee}")
    page.wait_for_load_state("networkidle")


# Mesures prises dans la page : débordement horizontal, cibles tactiles, police Inter (NF-04, docs/CONVENTIONS.md).
MESURES_JS = """
() => {
  const largeur = document.documentElement.clientWidth;
  const visible = e => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 2 && r.height > 2 && r.right > 0 && r.bottom > 0 && s.visibility !== "hidden";
  };
  const decrire = e => {
    const r = e.getBoundingClientRect();
    const nom = (e.getAttribute("aria-label") || e.innerText || e.name || e.id || "").trim().slice(0, 40);
    return `${e.tagName.toLowerCase()}${e.className ? "." + String(e.className).split(" ")[0] : ""} « ${nom} » `
      + `${Math.round(r.width)}×${Math.round(r.height)}`;
  };
  const debordants = [...document.querySelectorAll("body *")]
    .filter(visible)
    .filter(e => e.getBoundingClientRect().right > largeur + 1)
    .filter(e => !e.parentElement.closest("[class*=defile], .ak-tableau-conteneur, [style*=overflow]"))
    .slice(0, 5).map(decrire);
  const selecteur = "button, input:not([type=hidden]), select, textarea, a.ak-btn, [role=button], .ak-barre-bas a";
  const petites = [...document.querySelectorAll(selecteur)]
    .map(e => (e.type === "checkbox" || e.type === "radio") && e.closest("label") ? e.closest("label") : e)
    .filter(visible)
    .filter(e => { const r = e.getBoundingClientRect(); return Math.min(r.width, r.height) < 43.5; })
    .map(decrire);
  return {
    defilement: document.documentElement.scrollWidth - largeur,
    debordants,
    petites: [...new Set(petites)],
    // Police auto-hébergée chargée et utilisée, espace fine des milliers comprise.
    inter: [...document.fonts].some(f => f.family.replace(/"/g, "") === "Inter" && f.status === "loaded")
      && document.fonts.check("16px Inter", "1\\u202f950\\u202f000 FCFA"),
  };
}
"""


def mesurer(page):
    page.evaluate("document.fonts.ready.then(() => true)")
    return page.evaluate(MESURES_JS)
