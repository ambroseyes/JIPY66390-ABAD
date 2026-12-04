// Fenêtre « Détails » du choix du type de compte : élément <dialog> natif, élément natif, aucune bibliothèque.
document.addEventListener("DOMContentLoaded", function () {
    var dialogue = document.getElementById("modal-footer");
    if (!dialogue || typeof dialogue.showModal !== "function") { return; }
    ["modal-particulier", "modal-pro", "modal-entrep"].forEach(function (identifiant) {
        var declencheur = document.getElementById(identifiant);
        if (declencheur) { declencheur.addEventListener("click", function () { dialogue.showModal(); }); }
    });
    var fermer = dialogue.querySelector("[data-fermer]");
    if (fermer) { fermer.addEventListener("click", function () { dialogue.close(); }); }
});
