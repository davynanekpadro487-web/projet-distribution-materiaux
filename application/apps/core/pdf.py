"""Documents PDF avec WeasyPrint (F-28, F-41) : même typographie que l'écran, police Inter locale."""

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string


def rendre_pdf(request, gabarit, contexte, nom_fichier, telechargement=False):
    """Rend un gabarit HTML en PDF A4 ; aucune ressource externe n'est chargée."""
    import weasyprint

    statique = settings.BASE_DIR / "static"
    # Styles : aykan/tokens.css puis aykan/documents.css, résolus depuis static/ (base_url).
    html = render_to_string(gabarit, contexte, request=request)
    pdf = weasyprint.HTML(string=html, base_url=str(statique)).write_pdf()
    reponse = HttpResponse(pdf, content_type="application/pdf")
    disposition = "attachment" if telechargement else "inline"
    reponse["Content-Disposition"] = f'{disposition}; filename="{nom_fichier}"'
    return reponse
