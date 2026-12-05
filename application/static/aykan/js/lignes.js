// Saisie d'une commande ou d'un devis (F-21, F-25) : « Ajouter un produit » ajoute une ligne à partir du
// modèle du formset. Sorti de la page pour la politique de contenu (audit B6).
(function () {
  var bouton = document.querySelector("[data-ajouter-ligne]");
  var total = document.getElementById("id_ligne-TOTAL_FORMS");
  if (!bouton || !total) return;
  bouton.addEventListener("click", function () {
    var n = parseInt(total.value, 10);
    var html = document.getElementById("modele-ligne").innerHTML.replace(/__prefix__/g, n);
    document.getElementById("lignes").insertAdjacentHTML("beforeend", html);
    total.value = n + 1;
    var lignes = document.querySelectorAll("#lignes [data-ligne]");
    var champ = lignes.length ? lignes[lignes.length - 1].querySelector("select") : null;
    if (champ) champ.focus();
  });
})();
