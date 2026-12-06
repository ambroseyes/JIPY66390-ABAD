/* Coque : appliquée AVANT le premier affichage (script bloquant, dans <head>) pour éviter tout clignotement : marque la page « avec script », rétablit la
   largeur de la barre latérale choisie et applique le thème choisi (Clair, Sombre ou Système). Les préférences restent dans ce navigateur (aucun envoi).
   Un stockage inaccessible (navigation privée, blocage) ne casse rien : barre déployée, thème de l'appareil.
   `window.XXLTheme` est utilisé par static/js/theme.js (le sélecteur), pour qu'une seule copie de la règle « préférence -> thème appliqué » existe. */
(function () {
  "use strict";
  var racine = document.documentElement;
  var CLE_THEME = "xxl-ui-theme";
  var PREFERENCES = ["light", "dark", "system"];
  var appareilSombre = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

  racine.classList.add("js");
  try {
    if (localStorage.getItem("xxl-ui-barre") === "compacte") { racine.dataset.barre = "compacte"; }
  } catch (erreur) { /* préférence non lisible : barre déployée */ }

  function preferenceMemorisee() {
    try {
      var valeur = localStorage.getItem(CLE_THEME);
      return valeur === "light" || valeur === "dark" ? valeur : "system";     // absente ou illisible : Système
    } catch (erreur) { return "system"; }
  }

  // Pose la préférence (`data-theme-preference`) et le thème réellement appliqué (`data-theme`, toujours « light » ou « dark »).
  function appliquer(preference) {
    var choix = PREFERENCES.indexOf(preference) === -1 ? "system" : preference;
    var sombre = choix === "dark" || (choix === "system" && appareilSombre !== null && appareilSombre.matches);
    racine.dataset.themePreference = choix;
    racine.dataset.theme = sombre ? "dark" : "light";
    return choix;
  }

  window.XXLTheme = { cle: CLE_THEME, appareil: appareilSombre, lire: preferenceMemorisee, appliquer: appliquer };
  appliquer(preferenceMemorisee());
})();
