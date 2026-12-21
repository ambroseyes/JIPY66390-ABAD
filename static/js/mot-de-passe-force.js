// Indicateur de force du mot de passe : indication locale (rien n'est envoyé), l'élément <meter> natif suffit.
// Sans script, l'indicateur reste masqué et la liste des règles sous le champ s'applique seule ; le serveur valide dans tous les cas.
(function () {
    var NIVEAUX = ["très faible", "faible", "moyen", "bon", "très bon"];

    function score(valeur) {
        if (!valeur) { return -1; }
        var points = 0;
        if (valeur.length >= 8) { points += 1; }
        if (valeur.length >= 12) { points += 1; }
        if (/[a-z]/.test(valeur) && /[A-Z]/.test(valeur)) { points += 1; }
        if (/[0-9]/.test(valeur) && /[^A-Za-z0-9]/.test(valeur)) { points += 1; }
        return Math.min(points, 4);
    }

    document.addEventListener("DOMContentLoaded", function () {
        var champ = document.getElementById("id_password");
        var bloc = document.querySelector("[data-force-mdp]");
        if (!champ || !bloc) { return; }
        var jauge = bloc.querySelector("meter");
        var texte = bloc.querySelector("[data-force-texte]");
        bloc.hidden = false;
        champ.addEventListener("input", function () {
            var niveau = score(champ.value);
            jauge.value = Math.max(niveau, 0);
            texte.textContent = niveau < 0 ? "" : NIVEAUX[niveau];
        });
    });
})();
