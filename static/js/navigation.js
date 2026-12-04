/* Navigation sur petit écran : la ligne de liens défile ; on amène l'entrée courante (aria-current) dans la vue, au centre de sa ligne.
   Aucune lecture ni écriture hors de la page ; sans ce script la navigation reste utilisable (elle défile à la main). */
(function () {
  "use strict";
  var courantes = document.querySelectorAll(
    '.entete nav [aria-current="page"], .sous-navigation nav [aria-current="page"], .nav-locale [aria-current="page"]');
  Array.prototype.forEach.call(courantes, function (entree) {
    var ligne = entree.closest("nav, .nav-locale");
    if (!ligne || ligne.scrollWidth <= ligne.clientWidth) { return; }   // tout tient : rien à faire (grand écran)
    var decalage = entree.getBoundingClientRect().left - ligne.getBoundingClientRect().left;
    ligne.scrollLeft += decalage - (ligne.clientWidth - entree.offsetWidth) / 2;
  });
})();
