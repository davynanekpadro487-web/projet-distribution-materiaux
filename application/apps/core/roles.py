"""Rôles d'AYKAN Gestion : un groupe Django par rôle (F-03, RG-09, RG-22)."""

GERANT = "Gérant"
ADMINISTRATEUR = "Administrateur"
COMMERCIAL = "Commercial"
MAGASINIER = "Magasinier"
CHAUFFEUR = "Chauffeur"
CLIENT = "Client"

ROLES_INTERNES = (GERANT, ADMINISTRATEUR, COMMERCIAL, MAGASINIER, CHAUFFEUR)
TOUS_LES_ROLES = ROLES_INTERNES + (CLIENT,)
