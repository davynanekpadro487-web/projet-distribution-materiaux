// AYKAN Gestion : petits comportements partagés, sans dépendance.
(function () {
  // Ctrl K (ou ⌘ K) place le curseur dans la recherche de l'en-tête (F-13).
  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      var champ = document.getElementById("recherche-globale");
      if (champ) { e.preventDefault(); champ.focus(); champ.select(); }
    }
  });

  // Un filtre <select data-soumettre> envoie son formulaire dès qu'il change.
  document.querySelectorAll("select[data-soumettre]").forEach(function (liste) {
    liste.addEventListener("change", function () { liste.form.requestSubmit(); });
  });

  // Identifiant proposé à partir du nom : « Adjoua Kra » → « a.kra », tant qu'on ne l'a pas modifié.
  document.querySelectorAll("form[data-proposer-identifiant]").forEach(function (form) {
    var nom = form.querySelector("[name=nom_complet]");
    var identifiant = form.querySelector("[name=identifiant]");
    if (!nom || !identifiant) return;
    var touche = identifiant.value !== "";
    identifiant.addEventListener("input", function () { touche = identifiant.value !== ""; });
    nom.addEventListener("input", function () {
      if (touche) return;
      var mots = nom.value.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
        .replace(/[^a-z0-9\s]/g, " ").split(/\s+/).filter(Boolean);
      identifiant.value = mots.length > 1 ? mots[0][0] + "." + mots.slice(1).join("") : (mots[0] || "");
    });
  });

  // Bouton « Copier » : copie le texte de la cible dans le presse-papiers.
  document.querySelectorAll("[data-copier]").forEach(function (bouton) {
    bouton.addEventListener("click", function () {
      var cible = document.getElementById(bouton.getAttribute("data-copier"));
      var texte = cible.value !== undefined ? cible.value : cible.textContent;
      navigator.clipboard.writeText(texte.trim()).then(function () {
        var libelle = bouton.textContent;
        bouton.textContent = "Copié";
        setTimeout(function () { bouton.textContent = libelle; }, 2000);
      });
    });
  });
})();
