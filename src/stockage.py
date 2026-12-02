"""Stockage des fichiers téléversés, choisi par l'environnement (D4) : disque local par défaut, ou stockage objet S3.

Sans dépendance à Django, comme `src/dburl.py`, pour être testé sans configurer l'application. Aucun message d'erreur ne
reproduit une valeur : la clé secrète du stockage en fait partie.
"""
REQUISES = ("DJANGO_S3_BUCKET", "DJANGO_S3_ENDPOINT_URL", "DJANGO_S3_REGION",
            "DJANGO_S3_ACCESS_KEY_ID", "DJANGO_S3_SECRET_ACCESS_KEY")
SORTES = ("filesystem", "s3")
# Un lien signé vers un fichier public (logo, photo) ne vaut que quelques minutes : il ne se partage pas durablement.
DUREE_LIEN_SIGNE_SECONDES = 300
PREFIXE_PUBLIC, PREFIXE_PRIVE = "media", "prive"


def sorte_de_stockage(environ):
    sorte = (environ.get("DJANGO_FILE_STORAGE") or "filesystem").strip().lower()
    if sorte not in SORTES:
        raise RuntimeError("DJANGO_FILE_STORAGE doit valoir 'filesystem' ou 's3'.")
    return sorte


def stockages_depuis_env(environ):
    """Entrées `default` (fichiers publics) et `prive` (documents GED) de STORAGES pour un stockage objet S3.

    Un seul compartiment, **privé** : les deux préfixes ne sont jamais lisibles par tous. Les fichiers publics se lisent par
    lien signé et éphémère ; les documents privés n'ont aucun lien et ne sortent que par la vue de téléchargement contrôlée.
    """
    manquantes = [nom for nom in REQUISES if not (environ.get(nom) or "").strip()]
    if manquantes:
        raise RuntimeError("Stockage S3 : variables manquantes : " + ", ".join(manquantes) + ".")
    endpoint = environ["DJANGO_S3_ENDPOINT_URL"].strip()
    if not endpoint.lower().startswith("https://"):
        raise RuntimeError("DJANGO_S3_ENDPOINT_URL : https est exigé.")
    communes = {
        "bucket_name": environ["DJANGO_S3_BUCKET"].strip(),
        "endpoint_url": endpoint,
        "region_name": environ["DJANGO_S3_REGION"].strip(),
        "access_key": environ["DJANGO_S3_ACCESS_KEY_ID"].strip(),
        "secret_key": environ["DJANGO_S3_SECRET_ACCESS_KEY"].strip(),
        "default_acl": "private",
        "file_overwrite": False,  # jamais d'écrasement silencieux d'un fichier existant
        "querystring_auth": True,
        "querystring_expire": DUREE_LIEN_SIGNE_SECONDES,
        "signature_version": "s3v4",
    }
    return {
        "default": {"BACKEND": "storages.backends.s3.S3Storage",
                    "OPTIONS": {**communes, "location": PREFIXE_PUBLIC}},
        "prive": {"BACKEND": "md_GED.storage.StockagePriveS3",
                  "OPTIONS": {**communes, "location": PREFIXE_PRIVE}},
    }
