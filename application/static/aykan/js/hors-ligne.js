// AYKAN Gestion — saisies du terrain hors ligne (NF-06).
// Hors ligne, la confirmation de livraison, l'encaissement, la sortie et la casse sont gardés dans
// IndexedDB, horodatés, puis envoyés dans l'ordre au retour du réseau. Chaque saisie porte un
// identifiant créé ici (uuid_client) : un renvoi ne crée jamais de doublon côté serveur.
// En ligne, le formulaire part avec la même clé ; si la réponse n'arrive pas (réseau faible, Wi-Fi
// sans Internet, serveur injoignable), la saisie rejoint la file au lieu d'être perdue (Q58).
(function () {
  "use strict";
  var BASE = "aykan-terrain", FILE = "file", REFUSEES = "aykan-refusees";
  var corps = document.body;
  var urlEtat = corps.getAttribute("data-api-etat");
  if (!urlEtat || !("indexedDB" in window)) return;

  function nouvelId() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = Math.random() * 16 | 0; return (c === "x" ? r : (r & 0x3 | 0x8)).toString(16);
    });
  }
  function ouvrir() {
    return new Promise(function (ok, ko) {
      var r = indexedDB.open(BASE, 1);
      r.onupgradeneeded = function () { r.result.createObjectStore(FILE, { keyPath: "rang", autoIncrement: true }); };
      r.onsuccess = function () { ok(r.result); };
      r.onerror = function () { ko(r.error); };
    });
  }
  function operation(mode, fn) {
    return ouvrir().then(function (db) {
      return new Promise(function (ok, ko) {
        var tx = db.transaction(FILE, mode), store = tx.objectStore(FILE), resultat = fn(store);
        tx.oncomplete = function () { ok(resultat && resultat.result); };
        tx.onerror = function () { ko(tx.error); };
      });
    });
  }
  function ajouter(saisie) { return operation("readwrite", function (s) { return s.add(saisie); }); }
  function toutes() { return operation("readonly", function (s) { return s.getAll(); }); }
  function retirer(rang) { return operation("readwrite", function (s) { return s.delete(rang); }); }
  function remplacer(saisie) { return operation("readwrite", function (s) { return s.put(saisie); }); }

  // ---------------------------------------------------------------- heure du serveur
  // Écart entre l'horloge du serveur et celle du téléphone, mesuré à chaque contact réseau.
  // Une saisie hors ligne est datée à l'heure du serveur, même si le téléphone n'est pas à l'heure.
  var DECALAGE = "aykan-decalage";
  function noterHeure(etat) {
    var serveur = etat && Date.parse(etat.maintenant);
    if (!serveur) return;
    try { localStorage.setItem(DECALAGE, String(serveur - Date.now())); } catch (e) { /* stockage indisponible */ }
  }
  function heureServeur() {
    var decalage = 0;
    try { decalage = parseInt(localStorage.getItem(DECALAGE), 10) || 0; } catch (e) { decalage = 0; }
    return new Date(Date.now() + decalage).toISOString();
  }
  // Un appel réseau qui ne répond pas en 30 s est tenu pour échoué : sur un réseau faible, le
  // navigateur peut attendre plusieurs minutes avant d'abandonner.
  var DELAI = 30000;
  function appel(url, options) {
    options = options || {};
    options.credentials = "same-origin";
    var controle = "AbortController" in window ? new AbortController() : null;
    if (controle) options.signal = controle.signal;
    var minuterie = setTimeout(function () { if (controle) controle.abort(); }, DELAI);
    return fetch(url, options).then(
      function (rep) { clearTimeout(minuterie); return rep; },
      function (e) { clearTimeout(minuterie); throw e; });
  }
  function recalerHorloge() {
    if (!navigator.onLine) return Promise.resolve();
    return appel(urlEtat, { headers: { Accept: "application/json" } })
      .then(function (rep) { return rep.ok && !rep.redirected ? rep.json().then(noterHeure) : null; })
      .catch(function () { /* réseau coupé entre-temps : on garde le dernier écart connu */ });
  }

  // ---------------------------------------------------------------- indicateur ak-reseau
  function indicateur(etat, attente, texte) {
    document.querySelectorAll("[data-reseau]").forEach(function (el) {
      el.classList.remove("ak-reseau--ok", "ak-reseau--hors-ligne", "ak-reseau--sync");
      el.classList.add("ak-reseau--" + etat);
      var libelle = el.querySelector("[data-reseau-libelle]"), compte = el.querySelector("[data-reseau-compte]");
      libelle.textContent = texte;
      if (compte) { compte.textContent = attente; compte.hidden = !attente; }
    });
  }
  // Dernier envoi de la file : "" (rien à signaler), "session" (reconnexion nécessaire) ou
  // "injoignable" (réseau présent mais serveur hors d'atteinte : réseau faible, Wi-Fi sans Internet).
  var obstacle = "";
  function rafraichir() {
    return toutes().then(function (tout) {
      var file = tout.filter(function (s) { return !s.de_cote; }), n = file.length;
      if (!navigator.onLine) indicateur("hors-ligne", n, n ? "Hors ligne · en attente" : "Hors ligne");
      else if (n && obstacle === "session") indicateur("hors-ligne", n, "Reconnectez-vous pour envoyer");
      else if (n && obstacle === "injoignable") indicateur("hors-ligne", n, "Réseau instable · en attente");
      else if (n) indicateur("sync", n, "À envoyer");
      else indicateur("ok", 0, "Synchronisé");
      marquerTournee(tout);
      afficherDeCote(tout.filter(function (s) { return s.de_cote; }));
      return n;
    });
  }
  function marquerTournee(file) {
    var enAttente = {};
    file.forEach(function (s) { if (s.livraison) enAttente[s.livraison] = true; });
    document.querySelectorAll("[data-livraison]").forEach(function (carte) {
      var note = carte.querySelector("[data-attente]");
      if (note) note.hidden = !enAttente[carte.getAttribute("data-livraison")];
    });
  }

  // ---------------------------------------------------------------- envoi dans l'ordre
  // Réponses d'un serveur hors d'atteinte (proxy sans application derrière) : la file attend.
  var INJOIGNABLE = [502, 503, 504];
  // Une saisie que le serveur ne sait pas traiter (erreur 500, 400, 413…) est réessayée ; au bout de
  // ESSAIS_MAX échecs, elle est mise de côté (gardée sur le téléphone, à revoir avec le bureau) et les
  // suivantes partent : une seule saisie ne bloque plus toute la file (audit A3).
  var ESSAIS_MAX = 3;
  function echec(saisie, statut) {
    saisie.essais = (saisie.essais || 0) + 1;
    saisie.dernier_statut = statut;
    if (saisie.essais >= ESSAIS_MAX) saisie.de_cote = true;
    return remplacer(saisie).then(function () { return !!saisie.de_cote; });
  }
  var envoiEnCours = false;
  function synchroniser() {
    if (envoiEnCours || !navigator.onLine) return Promise.resolve();
    return toutes().then(function (tout) {
      var file = tout.filter(function (s) { return !s.de_cote; });
      if (!file.length) return rafraichir();
      envoiEnCours = true;
      indicateur("sync", file.length, "Synchronisation…");
      return appel(urlEtat, { headers: { Accept: "application/json" } })
        .then(function (rep) {
          if (!rep.ok || rep.redirected) throw new Error("session");
          return rep.json();
        })
        .then(function (etat) {
          obstacle = "";
          noterHeure(etat);
          return file.reduce(function (suite, saisie) {
            return suite.then(function (continuer) {
              if (!continuer) return false;
              return appel(saisie.url, {
                method: "POST",
                headers: { "Content-Type": "application/json", "X-CSRFToken": etat.csrf, Accept: "application/json" },
                body: JSON.stringify(saisie.donnees),
              }).then(function (rep) {
                if (rep.status === 200 || rep.status === 201) return retirer(saisie.rang).then(function () { return true; });
                if (rep.status === 422) {
                  // Refusée par une règle de gestion : inutile de renvoyer, on la montre à l'utilisateur.
                  return rep.json().catch(function () { return {}; }).then(function (corpsRep) {
                    noterRefus(saisie, corpsRep.erreur || "Saisie refusée");
                    return retirer(saisie.rang).then(function () { return true; });
                  });
                }
                if (INJOIGNABLE.indexOf(rep.status) >= 0) { obstacle = "injoignable"; return false; }
                // Erreur propre à cette saisie (500, 400, 413…) : comptée ; on s'arrête, ou on la met de côté.
                return echec(saisie, rep.status);
              });
            });
          }, Promise.resolve(true));
        })
        .catch(function (e) {
          // Session expirée, ou réseau présent mais serveur injoignable : la file attend, la relance réessaiera.
          obstacle = e && e.message === "session" ? "session" : "injoignable";
        })
        .then(function () { envoiEnCours = false; afficherRefus(); return rafraichir(); });
    });
  }

  function noterRefus(saisie, erreur) {
    try {
      var liste = JSON.parse(localStorage.getItem(REFUSEES) || "[]");
      liste.push({ libelle: saisie.libelle, erreur: erreur, le: new Date().toISOString() });
      localStorage.setItem(REFUSEES, JSON.stringify(liste.slice(-10)));
    } catch (e) { /* stockage indisponible : le journal serveur garde la trace */ }
  }
  function afficherRefus() {
    var zone = document.querySelector("[data-refus]");
    if (!zone) return;
    var liste = [];
    try { liste = JSON.parse(localStorage.getItem(REFUSEES) || "[]"); } catch (e) { liste = []; }
    zone.hidden = !liste.length;
    zone.querySelector(".ak-alerte__texte").textContent = liste.map(function (r) { return r.libelle + " : " + r.erreur; }).join(" · ");
  }
  function afficherDeCote(liste) {
    var zone = document.querySelector("[data-de-cote]");
    if (!zone) return;
    zone.hidden = !liste.length;
    zone.querySelector(".ak-alerte__texte").textContent = liste.map(function (s) {
      return s.libelle + " : le serveur l'a refusée " + (s.essais || 0) + " fois (erreur " + (s.dernier_statut || "?") + ")";
    }).join(" · ") + (liste.length ? ". Elle reste gardée sur ce téléphone\u202f; les saisies suivantes sont parties." : "");
  }
  function deCote() { return toutes().then(function (tout) { return tout.filter(function (s) { return s.de_cote; }); }); }
  document.addEventListener("click", function (e) {
    if (e.target.matches("[data-effacer-refus]")) { try { localStorage.removeItem(REFUSEES); } catch (x) { /* rien */ } afficherRefus(); }
    if (e.target.matches("[data-reessayer]")) {
      // Remise en file, à la suite : le serveur a peut-être été corrigé depuis.
      deCote().then(function (liste) {
        return Promise.all(liste.map(function (s) { delete s.de_cote; s.essais = 0; return remplacer(s); }));
      }).then(function () { obstacle = ""; return rafraichir(); }).then(synchroniser);
    }
    if (e.target.matches("[data-retirer-de-cote]") &&
        window.confirm("Retirer les saisies mises de côté ? Elles ne seront jamais envoyées.")) {
      deCote().then(function (liste) {
        return Promise.all(liste.map(function (s) { return retirer(s.rang); }));
      }).then(rafraichir);
    }
  });

  // ---------------------------------------------------------------- formulaires du terrain
  function entier(v) { return parseInt(String(v || "0").replace(/[\s  ]/g, ""), 10) || 0; }
  function valeur(form, nom) { var el = form.querySelector("[name='" + nom + "']"); return el ? el.value : ""; }
  function coche(form, nom) { var el = form.querySelector("[name='" + nom + "']:checked"); return el ? el.value : ""; }
  // Photo du bon signé réduite sur le téléphone (1 600 px, JPEG) avant tout envoi : une photo de 3 à 6 Mo
  // devient environ 300 Ko, part vite sur un réseau faible et tient dans la file (audit A2).
  var COTE_PHOTO = 1600, QUALITE_PHOTO = 0.7;
  function reduirePhoto(fichier) {
    return new Promise(function (ok) {
      if (!fichier) return ok(null);
      var url = URL.createObjectURL(fichier), image = new Image();
      image.onload = function () {
        var echelle = Math.min(1, COTE_PHOTO / Math.max(image.naturalWidth, image.naturalHeight));
        var toile = document.createElement("canvas");
        toile.width = Math.round(image.naturalWidth * echelle);
        toile.height = Math.round(image.naturalHeight * echelle);
        toile.getContext("2d").drawImage(image, 0, 0, toile.width, toile.height);
        URL.revokeObjectURL(url);
        toile.toBlob(function (blob) { ok(blob || fichier); }, "image/jpeg", QUALITE_PHOTO);
      };
      // Format que le navigateur ne sait pas dessiner : la photo part telle quelle, le serveur juge.
      image.onerror = function () { URL.revokeObjectURL(url); ok(fichier); };
      image.src = url;
    });
  }
  function photoChoisie(form) {
    var input = form.querySelector("input[type=file][name='photo']");
    return input && input.files && input.files[0] ? input.files[0] : null;
  }
  function enDataUrl(blob) {
    return new Promise(function (ok) {
      if (!blob) return ok("");
      var lecteur = new FileReader();
      lecteur.onload = function () { ok(lecteur.result); };
      lecteur.onerror = function () { ok(""); };
      lecteur.readAsDataURL(blob);
    });
  }
  function lireFichier(form) { return reduirePhoto(photoChoisie(form)).then(enDataUrl); }
  var SERIALISEURS = {
    livraison: function (form) {
      var lignes = [];
      form.querySelectorAll("input[name^='livree-']").forEach(function (el) {
        var id = el.name.split("-")[1];
        lignes.push({ id: id, qte_livree: entier(el.value), motif: valeur(form, "motif-" + id) });
      });
      var encaissement = null;
      if (form.querySelector("[name='montant']")) {
        encaissement = { montant: entier(valeur(form, "montant")), canal: coche(form, "canal"),
                         reference: valeur(form, "reference"), uuid_client: valeur(form, "uuid_client") || nouvelId() };
      }
      return lireFichier(form).then(function (photo) {
        var signature = typeof window.aykanSignature === "function" ? window.aykanSignature() : valeur(form, "signature");
        return { lignes: lignes, nom_receptionnaire: valeur(form, "nom_receptionnaire"),
                 signature: signature, photo: photo, encaissement: encaissement };
      });
    },
    encaissement: function (form) {
      return Promise.resolve({ livraison: valeur(form, "livraison"), montant: entier(valeur(form, "montant")),
                               canal: coche(form, "canal"), reference: valeur(form, "reference"),
                               uuid_client: valeur(form, "uuid_client") });
    },
    sortie: function (form) {
      var quantites = {};
      form.querySelectorAll("input[name^='ligne-']").forEach(function (el) { quantites[el.name.split("-")[1]] = entier(el.value); });
      return Promise.resolve({ commande: valeur(form, "commande"), quantites: quantites });
    },
    incident: function (form) {
      return Promise.resolve({ nature: coche(form, "nature"), note: valeur(form, "note") });
    },
    casse: function (form) {
      return Promise.resolve({ produit: valeur(form, "casse-produit"), type: coche(form, "casse-type"),
                               quantite: entier(valeur(form, "casse-quantite")), motif: valeur(form, "casse-motif") });
    },
  };

  // Chaque saisie a une clé, la même en ligne et dans la file : le serveur ne la fait qu'une fois.
  function cleDeSaisie(form) {
    // Une livraison ne se confirme qu'une fois : son identifiant sert de clé, une double saisie est ignorée.
    // (un incident porte data-livraison pour l'affichage, mais garde sa propre clé : il peut y en avoir plusieurs)
    if (form.getAttribute("data-serialiseur") === "livraison") return form.getAttribute("data-livraison");
    if (valeur(form, "uuid_client")) return valeur(form, "uuid_client"); // encaissement : clé donnée par la page
    if (!form.dataset.cle) form.dataset.cle = nouvelId();
    return form.dataset.cle;
  }
  function preparer(form, cle) {
    var champ = form.querySelector("input[name='uuid_saisie']");
    if (!champ) {
      champ = document.createElement("input");
      champ.type = "hidden"; champ.name = "uuid_saisie";
      form.appendChild(champ);
    }
    champ.value = cle;
    var signature = form.querySelector("input[type=hidden][name='signature']");
    if (signature && typeof window.aykanSignature === "function") signature.value = window.aykanSignature();
  }
  function boutons(form, actifs) {
    form.querySelectorAll("button[type=submit]").forEach(function (b) { b.disabled = !actifs; });
  }
  // Erreur du serveur à l'envoi en ligne : rien n'est enregistré (transaction annulée). On le dit sur la
  // page, le formulaire reste rempli et peut être renvoyé ; la saisie ne part pas en file (audit A3).
  function erreurServeur(form) {
    var zone = form.querySelector("[data-erreur-serveur]");
    if (!zone) {
      zone = document.createElement("div");
      zone.className = "ak-alerte ak-alerte--danger";
      zone.setAttribute("role", "alert");
      zone.setAttribute("data-erreur-serveur", "");
      zone.innerHTML = '<div class="ak-alerte__corps"><p class="ak-alerte__titre">Erreur du serveur</p>' +
        '<p class="ak-alerte__texte">La saisie n\u2019est pas enregistrée. Vérifiez les champs et renvoyez-la\u202f; ' +
        'si l\u2019erreur revient, prévenez le bureau.</p></div>';
      form.insertBefore(zone, form.firstChild);
    }
    zone.hidden = false;
    zone.scrollIntoView({ block: "center" });
    delete form.dataset.envoi;
    boutons(form, true);
  }
  function terminer(form) {
    var retour = form.getAttribute("data-retour");
    if (retour) { window.location.href = retour; return; }
    delete form.dataset.envoi; delete form.dataset.cle; boutons(form, true);
    rafraichir();
  }

  function mettreEnFile(form, cle, saisieLe) {
    var nature = form.getAttribute("data-serialiseur");
    return SERIALISEURS[nature](form).then(function (donnees) {
      donnees.uuid_client = cle;
      donnees.saisie_le = saisieLe;
      return ajouter({ url: form.getAttribute("data-hors-ligne"), donnees: donnees, cree_le: saisieLe,
                       libelle: form.getAttribute("data-libelle") || nature, livraison: form.getAttribute("data-livraison") || "" });
    }).then(function () { terminer(form); });
  }

  function corpsDuFormulaire(form) {
    var donnees = new FormData(form), photo = photoChoisie(form);
    if (!photo) return Promise.resolve(donnees);
    return reduirePhoto(photo).then(function (reduite) {
      donnees.set("photo", reduite, "preuve.jpg");
      return donnees;
    });
  }

  function envoyerEnLigne(form, cle, saisieLe) {
    // getAttribute : le champ caché « action » de la casse masque la propriété form.action.
    return corpsDuFormulaire(form).then(function (corps) {
      return appel(form.getAttribute("action") || window.location.href, {
        method: "POST", body: corps, headers: { "X-Aykan-Envoi": "1", Accept: "application/json" },
      });
    }).then(function (rep) {
      var json = (rep.headers.get("Content-Type") || "").indexOf("application/json") === 0;
      if (rep.ok && json && !rep.redirected) {
        return rep.json().then(function (r) { window.location.href = r.retour; });
      }
      // Serveur injoignable (proxy sans application), ou session expirée (renvoi vers la connexion) :
      // la saisie attend dans la file.
      if (INJOIGNABLE.indexOf(rep.status) >= 0 || rep.redirected) return mettreEnFile(form, cle, saisieLe);
      // Erreur du serveur sur cette saisie : on l'affiche, la file ne la renverrait pas mieux.
      if (rep.status >= 500) return erreurServeur(form);
      // Refusée (champ à corriger, règle de gestion, droits) : envoi classique, la page affiche le message.
      // Rien n'a été enregistré ; la même clé repart avec le formulaire.
      HTMLFormElement.prototype.submit.call(form);
    }, function () {
      // Pas de réponse (réseau faible, Wi-Fi sans Internet, délai dépassé). Le serveur a peut-être reçu
      // la saisie : la file la renverra avec la même clé, et il ne la refera pas (Q58).
      obstacle = "injoignable";
      return mettreEnFile(form, cle, saisieLe);
    });
  }

  document.querySelectorAll("form[data-hors-ligne]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (e.defaultPrevented) return;
      e.preventDefault();
      if (form.dataset.envoi) return; // double appui : la saisie est déjà partie
      form.dataset.envoi = "1";
      boutons(form, false);
      var cle = cleDeSaisie(form), saisieLe = heureServeur();
      preparer(form, cle);
      if (!navigator.onLine) { mettreEnFile(form, cle, saisieLe); return; }
      // Des saisies attendent déjà : la nouvelle passe derrière elles, l'ordre est gardé.
      toutes().then(function (file) {
        return file.length ? mettreEnFile(form, cle, saisieLe) : envoyerEnLigne(form, cle, saisieLe);
      }).catch(function () { delete form.dataset.envoi; boutons(form, true); });
    });
  });
  // Retour arrière vers une page gardée en mémoire : le formulaire redevient utilisable, avec une clé neuve.
  window.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    document.querySelectorAll("form[data-hors-ligne]").forEach(function (form) {
      delete form.dataset.envoi; delete form.dataset.cle; boutons(form, true);
    });
  });

  // ---------------------------------------------------------------- service worker et pages à garder
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register(corps.getAttribute("data-service-worker"), { scope: "/" }).then(function () {
      var liens = Array.prototype.map.call(document.querySelectorAll("[data-a-garder]"), function (a) { return a.getAttribute("href"); });
      liens.push(window.location.pathname);
      if (navigator.serviceWorker.controller && liens.length) {
        navigator.serviceWorker.controller.postMessage({ type: "mettre-en-cache", urls: liens });
      }
    }).catch(function () { /* navigateur sans service worker : les saisies attendent tout de même dans IndexedDB */ });
  }

  window.addEventListener("online", synchroniser);
  window.addEventListener("offline", rafraichir);
  // Réseau présent mais serveur injoignable : pas d'événement « online » à attendre, on réessaie
  // régulièrement tant que des saisies attendent, et dès que le téléphone est rallumé (Q58).
  setInterval(synchroniser, 15000);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) synchroniser(); });
  rafraichir().then(synchroniser).then(recalerHorloge);
  afficherRefus();
})();
