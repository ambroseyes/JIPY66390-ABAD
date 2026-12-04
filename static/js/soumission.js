// Verrou d'envoi : un formulaire POST ne part qu'une fois à la fois (double clic, réseau lent).
// - Le bouton reste actif (sa valeur éventuelle est envoyée) ; il porte aria-busy et un indicateur de chargement (CSS).
// - Un message d'état est annoncé aux lecteurs d'écran. Désactivation par formulaire : attribut data-sans-verrou.
// - Si la page ne change pas (téléchargement, erreur réseau), le verrou est levé après un délai ; il l'est aussi au retour (pageshow).
(function () {
    "use strict";

    var DELAI_DE_DEVERROUILLAGE_MS = 8000;
    var MESSAGE_ENVOI = "Envoi en cours…";

    function zoneDEtat(form) {
        var zone = form.querySelector("[data-etat-envoi]");
        if (!zone) {
            zone = document.createElement("p");
            zone.className = "visuellement-cache";
            zone.setAttribute("role", "status");
            zone.setAttribute("data-etat-envoi", "");
            form.appendChild(zone);
        }
        return zone;
    }

    function deverrouiller(form) {
        delete form.dataset.envoye;
        Array.prototype.forEach.call(form.querySelectorAll('[aria-busy="true"]'), function (bouton) {
            bouton.removeAttribute("aria-busy");
        });
        var zone = form.querySelector("[data-etat-envoi]");
        if (zone) { zone.textContent = ""; }
    }

    function verrouiller(form, declencheur) {
        form.dataset.envoye = "1";
        if (declencheur) { declencheur.setAttribute("aria-busy", "true"); }
        zoneDEtat(form).textContent = MESSAGE_ENVOI;
        window.setTimeout(function () { deverrouiller(form); }, DELAI_DE_DEVERROUILLAGE_MS);
    }

    function estUnEnvoiAVerrouiller(form) {
        if (!(form instanceof HTMLFormElement)) { return false; }
        if ((form.method || "").toLowerCase() !== "post" || form.hasAttribute("data-sans-verrou")) { return false; }
        return !form.target || form.target === "_self";
    }

    document.addEventListener("submit", function (evenement) {
        var form = evenement.target;
        if (evenement.defaultPrevented || !estUnEnvoiAVerrouiller(form)) { return; }
        if (form.dataset.envoye === "1") {
            evenement.preventDefault();
            return;
        }
        verrouiller(form, evenement.submitter || form.querySelector('[type="submit"]'));
    });

    window.addEventListener("pageshow", function (evenement) {
        if (!evenement.persisted) { return; }
        Array.prototype.forEach.call(document.forms, deverrouiller);
    });
})();
