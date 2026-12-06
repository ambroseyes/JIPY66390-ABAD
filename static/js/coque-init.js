/* Coque : appliquée AVANT le premier affichage (script bloquant, dans <head>) pour éviter tout clignotement : marque la page « avec script » et rétablit la
   largeur de la barre latérale choisie. La préférence reste dans ce navigateur (aucun envoi). Un stockage inaccessible (navigation privée, blocage) ne casse rien. */
(function () {
  "use strict";
  var racine = document.documentElement;
  racine.classList.add("js");
  try {
    if (localStorage.getItem("xxl-ui-barre") === "compacte") { racine.dataset.barre = "compacte"; }
  } catch (erreur) { /* préférence non lisible : barre déployée */ }
})();
