"""Routes d'AYKAN Gestion. Chaque application déclare ses propres chemins."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("apps.accounts.urls")),
    path("", include("apps.core.urls")),
    path("", include("apps.dashboard.urls")),
    path("", include("apps.catalog.urls")),
    path("", include("apps.clients.urls")),
    path("", include("apps.orders.urls")),
    path("", include("apps.stock.urls")),
    path("", include("apps.deliveries.urls")),
    path("", include("apps.payments.urls")),
    path("portail/", include("apps.portal.urls")),
    path("api/terrain/", include("apps.core.urls_api")),
    path("admin/", admin.site.urls),
]

# Les preuves de livraison (``media/``) ne sont jamais servies directement, même en développement : elles passent
# par la vue ``deliveries:preuve``, qui applique la règle des documents (audit A8, Q39).
