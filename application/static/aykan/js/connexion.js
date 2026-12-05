// Affiche ou masque le mot de passe sur l'écran de connexion.
document.querySelectorAll("[data-afficher-secret]").forEach(function (bouton) {
  var champ = document.getElementById(bouton.getAttribute("data-afficher-secret"));
  bouton.addEventListener("click", function () {
    var visible = champ.type === "text";
    champ.type = visible ? "password" : "text";
    bouton.setAttribute("aria-label", visible ? "Afficher le mot de passe" : "Masquer le mot de passe");
    bouton.setAttribute("aria-pressed", visible ? "false" : "true");
  });
});

// À la connexion, on oublie les pages gardées pour le compte précédent (les saisies en attente restent).
if ("caches" in window) {
  caches.keys().then(function (cles) { cles.forEach(function (c) { caches.delete(c); }); });
}
