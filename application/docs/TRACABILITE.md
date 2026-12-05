# Traçabilité : cahier des charges → application → tests

Document généré par `python manage.py tracabilite` à partir du cahier des charges et des tests. Un test est rattaché à une référence quand son nom, sa docstring ou la docstring de son fichier la cite. La colonne « nommés » compte les tests qui la citent eux-mêmes (`test_rg15_…`).

## Règles de gestion

| Règle | Objet | Tests | Nommés | Fichiers de tests |
| --- | --- | --- | --- | --- |
| RG-01 | stock disponible | 4 | 3 | `test_stock_disponible.py` |
| RG-02 | unité de stock | 13 | 2 | `test_catalogue.py`, `test_stock_disponible.py` |
| RG-03 | réservation | 23 | 3 | `test_commandes.py`, `test_stock_disponible.py` |
| RG-04 | disponibilité | 22 | 1 | `test_commandes.py` |
| RG-05 | production | 16 | 2 | `test_operations.py` |
| RG-06 | casse et effet sur le stock | 35 | 4 | `test_casse_inalterable.py`, `test_livraisons.py`, `test_operations.py`, `test_saisies_illisibles.py`, `test_seed_demo.py` |
| RG-07 | traçabilité | 33 | 9 | `test_admin_lecture_seule.py`, `test_casse_inalterable.py`, `test_complements.py`, `test_operations.py`, `test_tracabilite.py` |
| RG-08 | inventaire | 22 | 6 | `test_casse_inalterable.py`, `test_operations.py`, `test_scenario_demonstration.py`, `test_seed_demo.py` |
| RG-09 | séparation des tâches | 32 | 5 | `test_admin_lecture_seule.py`, `test_complements.py`, `test_fournisseurs.py`, `test_livree_non_encaissee.py`, `test_operations.py`, `test_roles.py` |
| RG-10 | sortie de stock | 19 | 3 | `test_operations.py`, `test_planification_chargement.py` |
| RG-11 | statuts de commande | 22 | 1 | `test_commandes.py` |
| RG-12 | livraison | 52 | 15 | `test_api_terrain.py`, `test_documents_proteges.py`, `test_ecrans_terrain.py`, `test_livraisons.py`, `test_lot5_terrain.py`, `test_photo_preuve.py`, `test_remise_depot.py`, `test_reseau_faible.py`, `test_saisies_illisibles.py` |
| RG-13 | retour / refus | 1 | 1 | `test_livraisons.py` |
| RG-14 | modes de paiement | 6 | 0 | `test_portail.py` |
| RG-15 | plafond de crédit | 53 | 15 | `test_clients.py`, `test_commandes.py`, `test_ecrans_clients.py`, `test_encours.py`, `test_portail.py`, `test_scenario_demonstration.py` |
| RG-16 | encaissement | 27 | 6 | `test_creances.py`, `test_encaissement_chauffeur.py`, `test_livraisons.py`, `test_scenario_demonstration.py`, `test_tableau_de_bord.py` |
| RG-17 | facture et paiement | 29 | 4 | `test_creances.py`, `test_encaissement_chauffeur.py`, `test_livree_non_encaissee.py` |
| RG-18 | compte client | 51 | 4 | `test_clients.py`, `test_commandes.py`, `test_ecrans_clients.py`, `test_portail.py`, `test_scenario_demonstration.py` |
| RG-19 | stock minimal | 3 | 0 | `test_complements.py` |
| RG-20 | devis | 13 | 9 | `test_devis.py`, `test_ecrans_devis.py` |
| RG-21 | remises et prix par palier | 23 | 7 | `test_catalogue.py`, `test_commandes.py`, `test_e2e_navigateurs.py`, `test_ecrans_devis.py`, `test_prix.py` |
| RG-22 | droits | 30 | 15 | `test_audit_acces.py`, `test_catalogue.py`, `test_clients.py`, `test_commandes.py`, `test_comptes.py`, `test_creances.py`, `test_documents_proteges.py`, `test_encaissement_chauffeur.py`, `test_operations.py`, `test_recherche_parametres.py`, `test_roles.py` |
| RG-23 | émission et numérotation des factures | 52 | 7 | `test_creances.py`, `test_date_facture.py`, `test_livraisons.py`, `test_numerotation.py`, `test_remise_depot.py`, `test_tours.py` |

## Besoins fonctionnels

| Besoin | Priorité | Où le voir | Tests |
| --- | --- | --- | --- |
| F-01 Connexion sécurisée par identifiant et mot de passe | Haute | Connexion | 8 |
| F-02 Création, modification et désactivation des comptes internes par… | Haute | Comptes et rôles | 29 |
| F-03 Attribution de rôles (Gérant, Administrateur, Commercial, Magasinier,… | Haute | Comptes et rôles | 29 |
| F-04 Création d'un compte client à partir du lien transmis par un commercial, puis… | Haute | Clients > Inviter, fiche client | 22 |
| F-05 Journal des actions sensibles (connexions, mouvements de stock, validations,… | Haute | Journal des actions | 26 |
| F-06 Réinitialisation du mot de passe | Moyenne | Mot de passe provisoire (comptes, fiche client) | 30 |
| F-07 Gérer le catalogue produits : code, désignation, catégorie (brique, pavé),… | Haute | Catalogue et prix | 12 |
| F-08 Gérer les clients : nom ou raison sociale, type (particulier, société),… | Haute | Clients, Clients et crédit | 22 |
| F-09 Gérer les **prix par palier de quantité** (prix dégressif) et les **remises par… | Moyenne | Catalogue et prix, Clients et crédit | 12 |
| F-10 Gérer les matières premières (ciment, sable, gravier…) : désignation, unité,… | Moyenne | Catalogue et prix > Matières premières | 12 |
| F-11 Gérer les camions (immatriculation, capacité, disponibilité) et les chauffeurs… | Moyenne | Camions | 8 |
| F-12 Gérer les fournisseurs de matières premières : coordonnées et produits fournis | Basse | Catalogue et prix > Fournisseurs | 9 |
| F-13 Rechercher et filtrer produits, clients, commandes et fournisseurs | Moyenne | Recherche de l'en-tête, filtres des listes | 14 |
| F-14 Enregistrer une production : date, produit, quantité produite, nombre de… | Haute | Production et casse | 16 |
| F-15 Déclarer une casse (production, stockage, chargement, transport) avec quantité,… | Haute | Production et casse | 17 |
| F-16 Enregistrer les sorties de stock au chargement d'un camion, rattachées à une… | Haute | Sorties, Sorties > Remettre (retrait au dépôt) | 32 |
| F-17 Consulter en temps réel le stock physique, réservé et disponible par produit,… | Haute | Stock | 16 |
| F-18 Réaliser un inventaire : saisie des quantités comptées, calcul automatique des… | Haute | Inventaire tournant (mobile) | 17 |
| F-19 Consulter l'historique complet des mouvements de stock par produit | Haute | Stock > historique d'un produit | 16 |
| F-20 Enregistrer les entrées et consommations de matières premières | Moyenne | Production et casse > Matières premières | 3 |
| F-21 Recevoir les commandes passées par les clients sur le portail | Haute | Portail > Ma commande, Commandes | 22 |
| F-22 Saisir une commande pour un client qui commande au bureau, par WhatsApp ou par… | Haute | Commandes > Nouvelle commande | 22 |
| F-23 Valider ou refuser une commande avec motif ; la validation réserve le stock… | Haute | Commande > Valider ou Refuser | 23 |
| F-24 Suivre le statut des commandes : En attente, Validée, En préparation, En… | Haute | Commandes, étapes de la commande | 22 |
| F-25 Annuler une commande avant préparation, avec libération du stock réservé | Moyenne | Commande > Annuler | 22 |
| F-26 Établir un devis avec une **durée de validité** et le transformer en commande… | Moyenne | Devis | 13 |
| F-27 Appliquer automatiquement les remises et prix par palier au calcul d'une… | Moyenne | Saisie de commande et de devis (détail du prix) | 3 |
| F-28 Générer le bon de commande et la facture au format PDF | Moyenne | PDF : bon de commande, facture, devis | 8 |
| F-29 Consulter le catalogue avec les prix et la disponibilité des produits | Haute | Portail > Catalogue | 6 |
| F-30 Passer une commande : produits, quantités, mode de réception (livraison ou… | Haute | Portail > Ma commande | 6 |
| F-31 Choisir le mode de paiement : à la livraison, ou différé pour les sociétés… | Haute | Portail > Ma commande | 6 |
| F-32 Suivre l'état de ses commandes en temps réel | Haute | Portail > Suivi | 6 |
| F-33 Consulter l'historique de ses commandes et télécharger ses factures | Moyenne | Portail > Factures | 6 |
| F-34 Gérer son profil (contact, adresses de livraison) | Basse | Portail > Mon compte (contact et adresse ; une seule adresse) | 5 |
| F-35 Recevoir des notifications de changement de statut (SMS ou WhatsApp, évolution… | Basse | Hors périmètre (Won't) | 0 |
| F-36 Planifier une livraison : commande, camion, chauffeur et date | Haute | Livraisons (planification, en plusieurs tours) | 36 |
| F-37 Permettre au chauffeur de consulter ses livraisons du jour : adresse, contact,… | Haute | Tournée du jour (mobile) | 13 |
| F-38 Confirmer la livraison avec la quantité livrée et une preuve (signature ou… | Haute | Tournée > Confirmer la livraison | 38 |
| F-39 Enregistrer un **refus ou un retour à la livraison** (total ou partiel) avec… | Moyenne | Confirmer la livraison > écart « Refusé par le client » | 1 |
| F-40 Signaler un incident : casse pendant le transport, client absent, retard | Moyenne | Tournée > Signaler un incident | 10 |
| F-41 Générer le bon de livraison | Moyenne | PDF : bon de livraison | 9 |
| F-42 Enregistrer un encaissement à la livraison : montant, mode (espèces, Wave,… | Haute | Confirmer la livraison, Encaissements (chauffeur) | 67 |
| F-43 Confirmer la remise des fonds par le commercial (rapprochement quotidien) | Haute | Encaissements (rapprochement) | 15 |
| F-44 Enregistrer le paiement différé d'une société (total ou partiel) et **mettre à… | Haute | Créances > Enregistrer un paiement, Commande > Paiement au bureau | 22 |
| F-45 Suivre les créances par client : montant dû, échéance et retard | Haute | Créances | 8 |
| F-46 Afficher la liste des créances échues à relancer | Moyenne | Créances > liste de relance, export CSV | 26 |
| F-47 Tableau de bord du gérant : ventes du jour et du mois, commandes en cours,… | Haute | Tableau de bord | 8 |
| F-48 Alertes : stock minimal atteint, écart d'inventaire, écart d'encaissement,… | Haute | Tableau de bord > À traiter | 27 |
| F-49 Rapports périodiques exportables (PDF ou Excel) | Moyenne | Rapports (PDF, CSV) | 8 |
| F-50 Statistiques : produits les plus vendus, meilleurs clients, évolution des ventes | Basse | Rapports > produits, clients, évolution sur 6 mois | 1 |

## Exigences non fonctionnelles

| Exigence | Catégorie | Mise en œuvre | Tests |
| --- | --- | --- | --- |
| NF-01 | Sécurité | Mots de passe hachés, CSRF, session expirée après 30 minutes, HTTPS et en-têtes en production, rôle vérifié à chaque vue | 29 |
| NF-02 | Confidentialité | noindex (balise et en-tête X-Robots-Tag), robots.txt bloquant, portail sur lien d'invitation signé | 21 |
| NF-03 | Ergonomie | Écrans en français, peu de champs, libellés concrets (design system AYKAN) | 0 |
| NF-04 | Compatibilité | Pages fluides de 390 à 1 440 px ; terrain et portail pensés pour le mobile | 10 |
| NF-05 | Performance | Pages mesurées entre 5 et 35 ms sur le jeu de démonstration, PDF en 180 ms | 10 |
| NF-06 | Réseau faible | Service worker, file IndexedDB, API idempotente par uuid_client, repli sur la file si le serveur ne répond pas, essais dans Chrome, Safari et Android | 57 |
| NF-07 | Disponibilité | Dépend de l'hébergement (hors du code) | 2 |
| NF-08 | Sauvegarde | python manage.py sauvegarder / restaurer, planification launchd ou cron, restauration essayée | 3 |
| NF-09 | Traçabilité | Rien ne s'efface : mouvements, encaissements, factures et journal inaltérables (RG-07) | 7 |
| NF-10 | Maintenabilité | Monolithe Django modulaire, services documentés, tests, dépôt Git | 2 |
| NF-11 | Protection des données | Consentement enregistré à l'inscription, information sur les données (loi n° 2013-450) | 18 |

Règles sans test : aucune.

## Tests qui citent une règle dans leur nom

- **RG-01** : `test_rg01_physique_somme_des_mouvements`, `test_rg01_rg03_seules_les_commandes_validees_reservent`, `test_rg01_la_sortie_au_chargement_libere_la_reservation`
- **RG-02** : `test_rg02_unite_verrouillee_des_qu_un_mouvement_existe`, `test_rg02_palette_seulement_pour_l_affichage`
- **RG-03** : `test_f23_rg03_validation_reserve_le_stock`, `test_f25_rg03_annulation_libere_le_stock`, `test_rg01_rg03_seules_les_commandes_validees_reservent`
- **RG-04** : `test_rg04_stock_insuffisant`
- **RG-05** : `test_rg05_production_seules_les_conformes_entrent`, `test_rg05_production_incoherente`
- **RG-06** : `test_rg06_motif_de_casse_limite_par_le_service`, `test_rg06_casse_transport_et_production_sans_mouvement`, `test_rg06_casse_stockage_sort_du_stock`, `test_rg06_casse_transport_et_production_refusees_ici`
- **RG-07** : `test_rg07_suppression_interdite`, `test_rg07_modification_en_masse_interdite`, `test_rg07_mouvement_fige`, `test_rg07_montant_encaissement_fige_mais_confirmation_possible`, `test_rg07_facture_seul_le_statut_change`, `test_rg07_journal_fige`, `test_rg07_admin_lecture_seule_sans_suppression`, `test_rg07_b3_une_casse_ne_se_supprime_pas`, `test_rg07_b3_une_casse_ne_se_modifie_pas`
- **RG-08** : `test_rg08_inventaire_br_pl_valide_apres_le_chargement_de_cmd_0013`, `test_rg08_b3_un_inventaire_valide_ne_se_modifie_ni_ne_se_supprime`, `test_rg08_b3_le_comptage_en_cours_se_valide_toujours`, `test_rg08_ecart_justifie_ajuste_et_alerte`, `test_rg08_petit_ecart_sans_alerte_et_sans_ecart_sans_mouvement`, `test_rg08_comptage_du_matin_valide_apres_une_sortie`
- **RG-09** : `test_f12_rg09_reserve_a_l_administrateur`, `test_rg09_commercial_ne_touche_pas_au_stock_ni_magasinier_aux_commandes`, `test_rg09_n1_seul_le_commercial_passe_en_creance`, `test_rg09_n1_lien_direct_refuse_au_gerant`, `test_rg09_seul_le_magasinier_modifie_le_stock`
- **RG-10** : `test_f36_rg10_planifiee_apres_un_chargement_partiel_la_livraison_porte_toute_la_commande`, `test_f16_rg10_sortie_complete_libere_la_reservation`, `test_rg10_pas_plus_que_commande_ni_sans_validation`
- **RG-11** : `test_rg11_transitions_interdites`
- **RG-12** : `test_q57_rg12_chaque_livraison_faite_de_la_demo_a_sa_signature`, `test_nf06_q58_saisie_refusee_ne_consomme_pas_sa_cle`, `test_rg12_nom_trop_long_a_l_ecran_message_et_champ_limite`, `test_rg12_photo_du_bon_signe_comme_preuve`, `test_rg12_photo_illisible_refusee_puis_renvoyee_corrigee`, `test_f42_wave_sans_reference_et_rg12_sans_preuve_refuses_a_l_ecran`, `test_rg12_preuve_et_receptionnaire_obligatoires`, `test_rg12_a7_fichier_qui_n_est_pas_une_image_refuse`, `test_rg12_a7_photo_redessinee_reduite_et_renommee`, `test_rg12_a7_photo_trop_lourde_refusee`, `test_rg12_a7_photo_aux_dimensions_demesurees_refusee`, `test_rg12_a7_api_photo_deguisee_refusee`, `test_rg12_a7_api_photo_acceptee_et_renommee`, `test_rg12_a7_signature_qui_n_est_pas_un_png_refusee`, `test_rg12_a7_signature_redessinee`
- **RG-13** : `test_rg13_f39_refus_partiel_retour_en_stock`
- **RG-15** : `test_rg15_credit_fixe_par_l_administrateur_seulement`, `test_rg15_differe_reserve_aux_societes`, `test_rg15_differe_grise_pour_un_particulier`, `test_rg15_donnee_incoherente_corrigee_a_l_enregistrement`, `test_rg15_liste_du_credit_filtrable`, `test_rg15_plafond_depasse`, `test_rg15_differe_reserve_aux_clients_autorises`, `test_rg15_plafond_depasse_accord_du_gerant`, `test_rg15_refus_du_gerant_motive`, `test_rg15_passer_a_la_livraison_et_valider`, `test_rg15_commandes_validees_non_facturees_comptent_dans_l_encours`, `test_rg15_la_commande_elle_meme_n_est_pas_comptee_deux_fois`, `test_rg15_seules_les_commandes_differees_en_cours_sont_engagees`, `test_rg15_fiche_commande_detaille_l_encours_engage`, `test_rg15_differe_absent_pour_un_particulier`
- **RG-16** : `test_rg16_le_gerant_resout_l_ecart`, `test_rg16_ecart_de_remise_alerte_le_gerant`, `test_cloture_refusee_tant_qu_un_ecart_de_caisse_est_ouvert`, `test_rg16_montant_declare_superieur_au_du_refuse`, `test_rg16_encaissement_apres_coup_limite_au_du`, `test_rg16_cloture_refusee_avec_le_bon_motif`
- **RG-17** : `test_rg17_reste_d_un_paiement_partiel_a_la_livraison_devient_une_creance`, `test_rg17_cloture_avec_le_reste_en_creance_puis_paiement_du_reste`, `test_rg17_paiement_complet_sans_creance`, `test_f46_rg17_n1_le_commercial_passe_le_du_en_creance`
- **RG-18** : `test_rg18_seul_le_commercial_valide`, `test_rg18_valider_le_compte_a_l_ecran`, `test_rg18_compte_non_valide`, `test_rg18_compte_en_attente_ne_commande_pas`
- **RG-20** : `test_rg20_transformation_garde_les_prix_du_devis`, `test_rg20_devis_expire_a_reediter`, `test_rg20_q66_un_devis_se_reedite_plusieurs_fois`, `test_rg20_b9_q66_double_clic_refuse`, `test_rg20_b9_q66_double_envoi_a_l_ecran`, `test_rg20_consulter_les_devis_n_ecrit_rien`, `test_rg20_tache_de_la_nuit_expire_les_devis`, `test_rg20_transformation_incomplete_ou_deja_faite`, `test_rg20_reedition_au_prix_courant_a_l_ecran`
- **RG-21** : `test_rg21_paliers_coherents`, `test_rg21_apercu_du_prix_recalcule_en_direct`, `test_f22_rg21_saisie_numero_et_prix`, `test_f26_rg21_etablir_un_devis_a_l_ecran`, `test_rg21_exemple_du_jeu_de_donnees`, `test_rg21_sous_le_palier_prix_catalogue`, `test_rg21_remise_sans_palier`
- **RG-22** : `test_rg22_seul_l_administrateur_cree_un_compte`, `test_rg22_creation_refusee_aux_autres_roles`, `test_rg22_seul_l_administrateur_modifie_le_catalogue`, `test_rg22_ecrans_clients_par_role`, `test_rg22_aucune_page_pour_un_anonyme`, `test_rg22_un_client_n_atteint_pas_l_espace_interne`, `test_a8_rg22_preuves_refusees_aux_autres_et_journalisees`, `test_rg22_parametres_interdits_aux_autres`, `test_rg22_chaque_ecran_reserve_a_ses_roles`, `test_rg22_refus_d_acces_journalise`, `test_rg22_le_gerant_ne_valide_pas`, `test_rg22_paiement_par_le_commercial_seulement`, `test_f42_rg22_encaissement_par_le_chauffeur_de_la_livraison_seulement`, `test_f42_rg22_api_refuse_l_encaissement_d_un_autre_chauffeur`, `test_rg22_gerant_voit_le_stock_sans_le_modifier`
- **RG-23** : `test_rg23_numeros_successifs_sans_trou`, `test_rg23_facture_suit_le_carnet_papier`, `test_rg23_tour_intermediaire_sans_facture_ni_changement_de_statut`, `test_rg23_facture_du_total_au_dernier_tour`, `test_rg23_ecart_au_dernier_tour_facture_le_livre_de_tous_les_tours`, `test_rg23_facture_datee_de_la_livraison_et_non_de_la_synchronisation`, `test_rg23_facture_en_ligne_datee_du_jour`
