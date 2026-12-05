// Inventaire (F-18, RG-08) : écart en direct, quantité comptée − théorique, en pièces et en pourcentage.
// Sorti de la page pour la politique de contenu (audit B6).
(function () {
  var champ = document.querySelector("[name=qte_comptee]"), bloc = document.getElementById("ecart");
  if (!champ || !bloc) return;
  var theorique = parseInt(bloc.dataset.theorique, 10);
  function majour() {
    var brut = champ.value.replace(/[\s  ]/g, "");
    if (!/^\d+$/.test(brut)) return;
    var ecart = parseInt(brut, 10) - theorique;
    var pct = theorique ? (ecart * 100 / theorique) : 0;
    var signe = ecart > 0 ? "+" : (ecart < 0 ? "−" : "");
    bloc.querySelector("b").textContent = ecart === 0 ? "Aucun écart" :
      "Écart : " + signe + Math.abs(ecart).toLocaleString("fr-FR") + " (" + signe + Math.abs(pct).toFixed(1).replace(".", ",") + " %)";
    bloc.classList.toggle("ak-ecart--nul", ecart === 0);
  }
  champ.addEventListener("input", majour);
  majour();
})();
