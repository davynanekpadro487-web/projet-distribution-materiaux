// Confirmation de livraison sur le téléphone : quantités livrées, montant ajusté, signature au doigt
// (F-38, RG-12, RG-13). Sorti de la page pour la politique de contenu (audit B6).
(function () {
  // Quantités livrées : boutons − / +, écart affiché et montant ajusté.
  var prix = {};
  var montant = document.getElementById("montant-du");
  if (montant) montant.dataset.prix.split(",").forEach(function (c) { var p = c.split(":"); prix[p[0]] = parseInt(p[1], 10); });
  function entier(v) { return parseInt(String(v).replace(/[\s  ]/g, ""), 10) || 0; }
  function fcfa(n) { return n.toLocaleString("fr-FR").replace(/\s/g, " ") + " FCFA"; }
  function majour() {
    var total = montant ? parseInt(montant.dataset.base || "0", 10) : 0; // tours précédents (Q41)
    document.querySelectorAll("[data-ligne]").forEach(function (bloc) {
      var champ = bloc.querySelector("input"), charge = parseInt(bloc.dataset.charge, 10);
      var qte = Math.max(0, Math.min(charge, entier(champ.value)));
      var ecart = charge - qte, zone = bloc.querySelector("[data-ecart]");
      zone.hidden = ecart === 0;
      bloc.querySelector("[data-ecart-texte]").textContent = "Écart : " + ecart.toLocaleString("fr-FR") + (champ.closest(".ak-saisie").textContent.indexOf("m²") >= 0 ? " m²" : " pièces");
      var id = champ.name.split("-")[1];
      if (prix[id]) total += qte * prix[id];
    });
    if (montant) {
      montant.textContent = fcfa(total);
      var saisie = document.querySelector("[name=montant]");
      if (saisie && !saisie.dataset.touche) saisie.value = total.toLocaleString("fr-FR").replace(/\s/g, " ");
    }
  }
  document.querySelectorAll("[data-ligne]").forEach(function (bloc) {
    var champ = bloc.querySelector("input"), pas = parseInt(bloc.dataset.pas, 10), charge = parseInt(bloc.dataset.charge, 10);
    bloc.querySelector("[data-moins]").addEventListener("click", function () { champ.value = Math.max(0, entier(champ.value) - pas); majour(); });
    bloc.querySelector("[data-plus]").addEventListener("click", function () { champ.value = Math.min(charge, entier(champ.value) + pas); majour(); });
    champ.addEventListener("input", majour);
  });
  var saisie = document.querySelector("[name=montant]");
  if (saisie) saisie.addEventListener("input", function () { saisie.dataset.touche = "1"; });

  // Signature au doigt sur le canevas ; envoyée en PNG avec le formulaire (RG-12).
  var canevas = document.getElementById("signature"), ctx = canevas.getContext("2d"), dessine = false, signe = false;
  function taille() { var r = canevas.getBoundingClientRect(); canevas.width = r.width; canevas.height = r.height;
    ctx.lineWidth = 2.5; ctx.lineCap = "round"; ctx.strokeStyle = "#152733"; }
  taille();
  function point(e) { var r = canevas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  canevas.addEventListener("pointerdown", function (e) { dessine = true; signe = true; var p = point(e); ctx.beginPath(); ctx.moveTo(p[0], p[1]); canevas.setPointerCapture(e.pointerId); });
  canevas.addEventListener("pointermove", function (e) { if (!dessine) return; var p = point(e); ctx.lineTo(p[0], p[1]); ctx.stroke(); });
  canevas.addEventListener("pointerup", function () { dessine = false; });
  document.getElementById("effacer-signature").addEventListener("click", function () { ctx.clearRect(0, 0, canevas.width, canevas.height); signe = false; });
  // Lue au moment de l'envoi, en ligne comme hors ligne (aykan/js/hors-ligne.js l'appelle aussi).
  window.aykanSignature = function () { return signe ? canevas.toDataURL("image/png") : ""; };
  document.getElementById("form-livraison").addEventListener("submit", function () {
    document.getElementById("signature-donnees").value = window.aykanSignature();
  });
  majour();
})();
