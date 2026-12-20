// Fenêtre de confirmation : amélioration progressive d'un formulaire POST portant data-confirmer="Question ?".
// - Sans ce script, le formulaire part directement, comme avant (le serveur reste seul juge).
// - Avec lui, un <dialog> natif s'ouvre (showModal : focus piégé, Échap qui annule, fond inerte) ; « Confirmer » renvoie le formulaire d'origine,
//   « Annuler » ou Échap rend le focus au bouton déclencheur. Le texte est inséré avec textContent : aucune injection de HTML.
(function () {
    "use strict";

    if (typeof HTMLDialogElement === "undefined") { return; }

    var dialogue = null;

    function creer() {
        var d = document.createElement("dialog");
        d.className = "modale";
        d.setAttribute("role", "alertdialog");
        d.setAttribute("aria-labelledby", "modale-question");
        var question = document.createElement("p");
        question.id = "modale-question";
        question.className = "modale__question";
        var actions = document.createElement("div");
        actions.className = "actions";
        var confirmer = document.createElement("button");
        confirmer.type = "button";
        confirmer.className = "bouton bouton--danger";
        confirmer.setAttribute("data-modale-confirmer", "");
        confirmer.textContent = "Confirmer";
        var annuler = document.createElement("button");
        annuler.type = "button";
        annuler.className = "bouton bouton--secondaire";
        annuler.setAttribute("data-modale-annuler", "");
        annuler.textContent = "Annuler";
        actions.appendChild(confirmer);
        actions.appendChild(annuler);
        d.appendChild(question);
        d.appendChild(actions);
        document.body.appendChild(d);
        return d;
    }

    function ouvrir(form, declencheur) {
        dialogue = dialogue || creer();
        dialogue.querySelector(".modale__question").textContent = form.getAttribute("data-confirmer");
        var confirmer = dialogue.querySelector("[data-modale-confirmer]");
        var annuler = dialogue.querySelector("[data-modale-annuler]");
        function fermer() {
            confirmer.onclick = null;
            annuler.onclick = null;
            if (dialogue.open) { dialogue.close(); }
            if (declencheur && declencheur.focus) { declencheur.focus(); }
        }
        confirmer.onclick = function () {
            form.setAttribute("data-confirme", "1");
            fermer();
            if (form.requestSubmit) { form.requestSubmit(declencheur || undefined); } else { form.submit(); }
        };
        annuler.onclick = fermer;
        dialogue.oncancel = function () { fermer(); };
        dialogue.showModal();
        annuler.focus();   // le choix par défaut est le plus sûr : ne rien faire
    }

    document.addEventListener("submit", function (evenement) {
        var form = evenement.target;
        if (!(form instanceof HTMLFormElement) || !form.hasAttribute("data-confirmer")) { return; }
        if (form.getAttribute("data-confirme") === "1") {
            form.removeAttribute("data-confirme");
            return;
        }
        evenement.preventDefault();
        evenement.stopImmediatePropagation();   // le verrou d'envoi ne doit pas se déclencher avant la confirmation
        ouvrir(form, evenement.submitter);
    }, true);
}());
