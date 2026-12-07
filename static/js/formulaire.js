/* Formulaires : (1) donne le focus au résumé d'erreurs dès l'ouverture de la page (le lecteur d'écran l'annonce, le clavier part de là) ;
   (2) fait fonctionner la bascule « afficher / masquer le mot de passe ». Aucune lecture ni écriture hors de la page : ni réseau, ni stockage.
   Sans ce script, le formulaire fonctionne (l'alerte est lue, la bascule reste cachée). */
(function () {
  "use strict";

  var resume = document.querySelector("[data-resume-erreurs]");
  if (resume) {
    resume.focus();
    if (typeof resume.scrollIntoView === "function") { resume.scrollIntoView({ block: "center" }); }
  }

  Array.prototype.forEach.call(document.querySelectorAll(".champ-mdp"), function (bloc) {
    var bouton = bloc.querySelector(".champ-mdp__bascule");
    var champ = bloc.querySelector("input");
    if (!bouton || !champ) { return; }
    bouton.hidden = false;
    bouton.addEventListener("click", function () {
      var visible = champ.type === "password";
      champ.type = visible ? "text" : "password";
      bouton.setAttribute("aria-pressed", visible ? "true" : "false");
      bouton.textContent = visible ? "Masquer le mot de passe" : "Afficher le mot de passe";
    });
  });

  // Modifications non enregistrées : le navigateur demande confirmation avant de quitter la page ; aucun message personnalisé, aucune donnée lue ailleurs.
  Array.prototype.forEach.call(document.querySelectorAll("form.formulaire"), function (formulaire) {
    var photo = function () { return new URLSearchParams(new FormData(formulaire)).toString(); };
    var depart = photo();
    var envoi = false;
    formulaire.addEventListener("submit", function () { envoi = true; });
    window.addEventListener("beforeunload", function (evenement) {
      if (!envoi && photo() !== depart) { evenement.preventDefault(); evenement.returnValue = ""; }
    });
  });
})();
