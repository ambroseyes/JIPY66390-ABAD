/* Coque : barre latérale rétractable (préférence mémorisée dans ce navigateur) et panneau de navigation escamotable sur petit écran.
   Aucun envoi réseau. Sans ce script, la navigation reste complète (la barre s'empile en haut de page sur petit écran, les boutons restent cachés). */
(function () {
  "use strict";
  var CLE = "xxl-ui-barre";
  var racine = document.documentElement;
  var barre = document.getElementById("barre-laterale");
  if (!barre) { return; }
  var reduire = document.querySelector("[data-coque-reduire]");
  var menu = document.querySelector("[data-coque-menu]");
  var fermer = document.querySelector("[data-coque-fermer]");
  var voile = document.querySelector("[data-coque-voile]");
  var principal = document.querySelector(".coque__principal");
  var petit = window.matchMedia("(max-width: 47.99rem)");

  function memoriser(valeur) {
    try { localStorage.setItem(CLE, valeur); } catch (erreur) { /* non mémorisée : le choix reste valable pour cette page */ }
  }

  function majReduire() {
    var compacte = racine.dataset.barre === "compacte";
    reduire.setAttribute("aria-expanded", compacte ? "false" : "true");
    reduire.querySelector(".visuellement-cache").textContent = compacte ? "Déployer le menu" : "Réduire le menu";
  }

  function ouvert() { return racine.hasAttribute("data-menu-ouvert"); }

  function basculerPanneau(ouvrir) {
    if (ouvrir) {
      racine.setAttribute("data-menu-ouvert", "");
      menu.setAttribute("aria-expanded", "true");
      principal.inert = true;                                   // le fond n'est plus atteignable au clavier ni lu par les lecteurs d'écran
      var premier = barre.querySelector("a[href]");
      if (premier) { premier.focus(); }
    } else {
      racine.removeAttribute("data-menu-ouvert");
      menu.setAttribute("aria-expanded", "false");
      principal.inert = false;
      menu.focus();
    }
  }

  if (reduire) {
    reduire.hidden = false;
    majReduire();
    reduire.addEventListener("click", function () {
      var compacte = racine.dataset.barre === "compacte";
      if (compacte) { delete racine.dataset.barre; } else { racine.dataset.barre = "compacte"; }
      memoriser(compacte ? "deployee" : "compacte");
      majReduire();
    });
  }

  if (menu) {
    menu.hidden = false;
    menu.addEventListener("click", function () { basculerPanneau(!ouvert()); });
  }
  if (fermer) {
    fermer.hidden = false;
    fermer.addEventListener("click", function () { basculerPanneau(false); });
  }
  if (voile) { voile.addEventListener("click", function () { if (ouvert()) { basculerPanneau(false); } }); }

  document.addEventListener("keydown", function (evenement) {
    if (evenement.key === "Escape" && ouvert()) { basculerPanneau(false); }
  });
  petit.addEventListener("change", function () {
    if (!petit.matches && ouvert()) {                           // retour à un écran large : le panneau n'a plus lieu d'être
      racine.removeAttribute("data-menu-ouvert");
      if (menu) { menu.setAttribute("aria-expanded", "false"); }
      principal.inert = false;
    }
  });

  // L'écran courant reste visible dans une barre qui défile. On règle le défilement de la barre elle-même : la méthode de défilement « vers l'élément » ferait aussi partir la
  // navigation au clavier APRÈS ce lien (le navigateur y place son point de départ), et le premier Tab sauterait le lien d'évitement.
  var courant = barre.querySelector('[aria-current="page"]');
  if (courant) {
    var haut = courant.getBoundingClientRect().top - barre.getBoundingClientRect().top;
    var bas = courant.getBoundingClientRect().bottom - barre.getBoundingClientRect().bottom;
    if (haut < 0) { barre.scrollTop += haut; } else if (bas > 0) { barre.scrollTop += bas; }
  }
})();
