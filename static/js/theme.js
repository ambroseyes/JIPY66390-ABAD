/* Sélecteur de thème (Clair / Sombre / Système) : la préférence est mémorisée dans ce navigateur seulement (aucun envoi) ; « Système » n'écrit rien et suit
   l'appareil, y compris quand il change pendant que la page est ouverte. Les autres onglets suivent le choix (évènement `storage`).
   Sans ce script, les boutons restent cachés et la page suit l'appareil. Un stockage inaccessible n'empêche pas le choix de valoir pour cette page. */
(function () {
  "use strict";
  var theme = window.XXLTheme;
  var choix = Array.prototype.slice.call(document.querySelectorAll("[data-theme-choix]"));
  if (!theme || choix.length === 0) { return; }

  function montrer(preference) {
    choix.forEach(function (groupe) {
      Array.prototype.forEach.call(groupe.querySelectorAll("[data-theme-valeur]"), function (bouton) {
        bouton.setAttribute("aria-pressed", bouton.getAttribute("data-theme-valeur") === preference ? "true" : "false");
      });
    });
  }

  function memoriser(preference) {
    try {
      if (preference === "system") { localStorage.removeItem(theme.cle); } else { localStorage.setItem(theme.cle, preference); }
    } catch (erreur) { /* non mémorisé : le choix reste valable pour cette page */ }
  }

  choix.forEach(function (groupe) {
    groupe.hidden = false;
    groupe.addEventListener("click", function (evenement) {
      var bouton = evenement.target.closest("[data-theme-valeur]");
      if (!bouton) { return; }
      var preference = bouton.getAttribute("data-theme-valeur");
      memoriser(preference);
      montrer(theme.appliquer(preference));
    });
  });
  montrer(document.documentElement.dataset.themePreference || "system");

  window.addEventListener("storage", function (evenement) {                       // un autre onglet a changé le choix
    if (evenement.key === theme.cle || evenement.key === null) { montrer(theme.appliquer(theme.lire())); }
  });
  if (theme.appareil !== null) {                                                    // l'appareil change : seul le mode Système le suit
    theme.appareil.addEventListener("change", function () {
      if (document.documentElement.dataset.themePreference === "system") { theme.appliquer("system"); }
    });
  }
})();
