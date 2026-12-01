# Mise en production sur Render

## Paramètres du service

| Champ Render | Valeur |
|---|---|
| Type et offre | Web Service, Starter |
| Source | Dépôt GitHub privé autorisé dans Render |
| Branch | `main` |
| Root Directory | Racine du dépôt, champ vide |
| Runtime | Python natif |
| Version Python | 3.12 via `.python-version` |
| Build Command | `bash build.sh` |
| Start Command | `bash start.sh` |
| Auto-Deploy | Off pour le premier lancement |
| Instances | 1 |
| Disque persistant | 2 Go, point de montage `/var/data` |
| Health Check Path | Champ vide pour la sonde TCP par défaut |

Render installe uv lorsque `uv.lock` est à la racine. Le build installe les dépendances verrouillées et collecte les fichiers statiques. Le démarrage vérifie le disque, crée le dossier `media`, applique les migrations puis lance Gunicorn avec un worker sur `0.0.0.0:$PORT`. Le disque est disponible au démarrage du service. Un redéploiement avec disque implique une brève interruption. [Versions Python](https://render.com/docs/python-version) · [uv](https://render.com/docs/uv-version) · [Disques persistants](https://render.com/docs/disks)

## Variables d’environnement

| Variable | Valeur |
|---|---|
| `DJANGO_ENV` | `production` |
| `DJANGO_SECRET_KEY` | Clé aléatoire propre à la production, enregistrée comme secret Render |
| `DJANGO_REGISTRATION_CODE_KEY` | Clé Fernet dédiée, à renseigner avant de remplacer le code d’inscription |
| `DJANGO_DATA_DIR` | `/var/data` |
| `DJANGO_EMAIL_MODE` | `disabled` pour le premier lancement |
| `DJANGO_ALLOWED_HOSTS` | À renseigner uniquement pour des noms d’hôte supplémentaires, séparés par des virgules, sans protocole ni joker |
| `RENDER`, `RENDER_EXTERNAL_HOSTNAME`, `PORT` | Fournies par Render |

La clé doit rester stable entre les déploiements. Elle peut être générée dans un terminal local avec `uv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`. Saisis-la directement dans Render. Le mode production force `DEBUG=False`, et Django déduit les origines CSRF HTTPS des hôtes autorisés. [Variables Render](https://render.com/docs/environment-variables) · [TLS sur Render](https://render.com/docs/tls)

Génère la clé du code d’inscription séparément avec `uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Conserve-la entre les déploiements, séparément des sauvegardes de la base. En cas de perte, le hash continue à valider le code existant. Pour retrouver la fonction de récupération, configure une nouvelle clé, puis remplace le code dans l’administration. Accorde la permission `accounts.reveal_registration_code` uniquement aux personnes autorisées à communiquer le code. [Fernet](https://cryptography.io/en/stable/fernet/)

HSTS est actif pendant 24 heures pour l’hôte servi. L’inclusion des sous-domaines et le préchargement sont désactivés pour le premier lancement. Cela explique les avertissements Django `security.W005` et `security.W021`. En développement, les variables documentées dans [.env.example](.env.example) permettent de conserver les chemins locaux.

Le mode `disabled` ne livre aucun courriel. Il convient à l’inscription par code et à la connexion actuelles. Les notifications, l’envoi d’invitations et une éventuelle réinitialisation du mot de passe par courriel restent indisponibles. Pour activer SMTP ultérieurement, choisis `DJANGO_EMAIL_MODE=smtp`, renseigne un vrai `DJANGO_SMTP_HOST` et `DJANGO_DEFAULT_FROM_EMAIL`, puis `DJANGO_SMTP_USER` et `DJANGO_SMTP_PASSWORD` si le fournisseur exige une authentification. Pour `DJANGO_SMTP_SECURITY`, utilise `starttls` (port 587) ou `ssl` (port 465). `DJANGO_SMTP_PORT` permet de préciser un autre port fourni par le service de messagerie.

La limitation des tentatives utilise des fenêtres de cinq minutes, avec des quotas par identifiant, adresse et parcours. Les compteurs résident dans la mémoire du worker. En production, l’adresse est lue dans `CF-Connecting-IP`, fourni et réécrit par l’entrée publique Render. En cas d’absence ou de valeur invalide, le service utilise l’adresse du pair réseau. Le réglage suppose que les autres services du réseau privé Render sont de confiance. [En-tête client sur Render](https://render.com/articles/host-pocketbase-on-render)

## Premier lancement

1. Une fois la révision prête et autorisée, rendre les sources, `uv.lock` et les scripts disponibles sur `main` dans le dépôt privé. Configurer le service et le disque avec les valeurs ci-dessus avant de déclencher le déploiement.
2. Vérifier les journaux du build et du démarrage. SQLite doit être sur `/var/data/db.sqlite3` et les médias sur `/var/data/media/`. Les statiques sont collectés dans `staticfiles/` du projet et servis par WhiteNoise. Les illustrations privées passent par Django. [Configuration WhiteNoise](https://whitenoise.readthedocs.io/en/stable/django.html)
3. Sur une base neuve, ouvrir le **Shell de l’instance en cours d’exécution** et créer le compte administrateur avec `uv run --no-sync python manage.py createsuperuser`. Si une base doit être reprise, la restaurer avec ses médias avant de créer les comptes nécessaires. [Shell Render](https://render.com/docs/ssh)
4. Dans l’administration, régler le code commun d’inscription, préparer puis publier l’édition et les énigmes dont les dates doivent ouvrir, en heure de Vancouver.
5. Vérifier le site avec un compte joueur distinct. Tester HTTPS, l’inscription, l’adhésion, une case accessible et une case future, l’image protégée, une soumission, une correction et le classement. Vérifier aussi l’admin, les CSS Unfold et calendrier, les cookies `Secure` et le refus de l’accès direct à `/media/`.

## Essai manuel local sur une base isolée

Depuis la racine du dépôt, utilise un terminal PowerShell pour créer une nouvelle base de test dans `.venv`. Ces commandes laissent `db.sqlite3` et `.env` intacts. Garde le même terminal pour retrouver les clés de cet essai.

```powershell
uv sync --locked
$env:UV_NO_ENV_FILE = 'true'
$env:PYTHON_DOTENV_DISABLED = '1'
$env:DJANGO_ENV = 'development'
$env:RENDER = 'false'
$env:DJANGO_DEBUG = 'true'
$env:DJANGO_ALLOWED_HOSTS = 'localhost,127.0.0.1'
$env:DJANGO_SECRET_KEY = (uv run --no-sync python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())').Trim()
$env:DJANGO_REGISTRATION_CODE_KEY = (uv run --no-sync python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())').Trim()
$env:CHRISTMAS_MANUAL_TEST_DIR = Join-Path (Get-Location) ('.venv\essai-local-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $env:CHRISTMAS_MANUAL_TEST_DIR | Out-Null
$launch = @'
import os
import sys
from pathlib import Path
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
from django.conf import settings
from django.core.management import execute_from_command_line
test_dir = Path(os.environ['CHRISTMAS_MANUAL_TEST_DIR'])
settings.DATABASES['default']['NAME'] = test_dir / 'db.sqlite3'
settings.MEDIA_ROOT = test_dir / 'media'
execute_from_command_line(['manage.py', *sys.argv[1:]])
'@
uv run --no-sync python -c $launch migrate --noinput
uv run --no-sync python -c $launch createsuperuser
uv run --no-sync python -c $launch runserver --noreload
```

1. Ouvre [l’admin local](http://127.0.0.1:8000/admin/) et configure un code de test. Enregistre, révèle et copie le code. Enregistre ensuite avec le champ de remplacement vide pour vérifier qu’il est conservé.
2. Crée une édition publiée ouverte aux inscriptions. Depuis sa fiche, ouvre le calendrier de gestion. Publie une énigme avec une durée de plusieurs jours et neutralise deux autres cases. Le plateau doit conserver 24 cases et afficher 22 énigmes jouables.
3. Dans une fenêtre privée, inscris un joueur et rejoins l’édition. Déconnecte-toi puis reconnecte-toi pour vérifier la redirection directe. Le plateau joueur doit rester épuré. Une case neutralisée doit refuser l’accès direct.
4. Soumets une réponse. Retrouve-la dans la fiche du participant, ouvre sa correction puis attribue un bonus depuis la fiche. Vérifie la progression et le classement. Les dates et heures s’affichent en heure de Vancouver.

## Sauvegarde manuelle

Active le mode maintenance, termine les opérations d’administration en cours et suspends les écritures provenant du réseau privé. Depuis le Shell de l’instance, lance ces commandes. SQLite effectue une copie cohérente via son API de sauvegarde, y compris lorsqu’il utilise des fichiers journaux. [Mode maintenance Render](https://render.com/docs/maintenance-mode)

```bash
(
set -euo pipefail
umask 077
mkdir -p "$DJANGO_DATA_DIR/backups"
export BACKUP_DIR="$(mktemp -d "$DJANGO_DATA_DIR/backups/snapshot-XXXXXXXX")"
uv run --no-sync python - <<'PY'
import os
import sqlite3
from contextlib import closing
from pathlib import Path

data = Path(os.environ["DJANGO_DATA_DIR"])
backup = Path(os.environ["BACKUP_DIR"])
with closing(sqlite3.connect((data / "db.sqlite3").as_uri() + "?mode=ro", uri=True)) as source:
    with closing(sqlite3.connect(backup / "db.sqlite3")) as target:
        source.backup(target)
        if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("La vérification de la sauvegarde SQLite a échoué.")
PY
tar -czf "$BACKUP_DIR/media.tar.gz" -C "$DJANGO_DATA_DIR" media
printf '%s\n' "$BACKUP_DIR"
)
```

Transférer le fichier SQLite et l’archive des médias ensemble vers un emplacement privé hors du disque Render. Vérifier leur présence avant de quitter le mode maintenance. Ces fichiers contiennent des données joueurs.

## Récupération

1. Activer le mode maintenance et suspendre les écritures privées. Faire une sauvegarde de l’état présent si les données restent lisibles.
2. Déposer la copie SQLite et l’archive de médias du même instant dans un répertoire privé. Renseigner `BACKUP_DIR` avec ce chemin dans le Shell de l’instance.
3. Vérifier la sauvegarde, préparer les médias dans un répertoire distinct et restaurer la base par l’API SQLite. Conserver l’ancien répertoire de médias jusqu’à validation.

```bash
(
set -euo pipefail
uv run --no-sync python - <<'PY'
import os
import sqlite3
import tarfile
from contextlib import closing
from pathlib import Path
from tempfile import mkdtemp

data = Path(os.environ["DJANGO_DATA_DIR"])
backup = Path(os.environ["BACKUP_DIR"]).resolve()
stage = Path(mkdtemp(prefix="restore-", dir=data))
with tarfile.open(backup / "media.tar.gz") as archive:
    archive.extractall(stage, filter="data")
if not (stage / "media").is_dir():
    raise SystemExit("Répertoire des médias absent de l’archive.")
with closing(sqlite3.connect((backup / "db.sqlite3").as_uri() + "?mode=ro", uri=True)) as source:
    if source.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise SystemExit("Sauvegarde SQLite invalide.")
    with closing(sqlite3.connect(data / "db.sqlite3")) as target:
        source.backup(target)
if (data / "media").exists():
    (data / "media").rename(stage / "media-avant-restauration")
(stage / "media").rename(data / "media")
PY
uv run --no-sync python manage.py migrate --noinput
)
```

4. Vérifier les comptes, les énigmes, les images et le classement. Quitter le mode maintenance après validation. Si SQLite ne peut pas ouvrir la base cible, conserver le mode maintenance et récupérer la base hors ligne avant de relancer le service.
