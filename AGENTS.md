# Christmas Website — Instructions de développement

## Collaboration
- Communiquer en français. Travailler par étapes courtes, expliquer les fichiers modifiés et les décisions prises.
- Inspecter les fichiers réels et git status avant toute modification. Ne pas supposer que toutes les propositions précédentes ont été appliquées.
- Ne pas écraser les modifications existantes, réinitialiser Git, supprimer la base ou modifier les secrets. Ne pas lire ou afficher les valeurs de .env sans nécessité.
- Utiliser uv sous Windows/PowerShell, Python 3.12. Vérifier la version Django installée dans pyproject.toml et uv.lock. Ne pas changer les dépendances sans justification.
- Exécuter `uv run python manage.py check` et `uv run python manage.py test` après les modifications pertinentes. Signaler les tests non exécutés et les erreurs. Ne pas créer de commit sans demande.

## Projet et architecture
Site privé de calendrier de l'Avent, éditions annuelles à partir de 2026, 24 cases par édition. Django, SQLite en développement, templates Django, CSS et SVG. Administration django-unfold en français. Fuseau America/Vancouver. Configuration sensible dans .env, exemple dans .env.example. Applications accounts (authentification), games (éditions et énigmes), scoring (réponses et classement), shop (prévu). Ne pas introduire de framework frontend sans accord.

## Authentification
Utilisateur personnalisé accounts.User, email unique comme identifiant, pseudo unique, mot de passe minimum 12 caractères, hash Django PBKDF2 (pas Argon2). Code d'inscription commun configuré manuellement dans l'administration, vérifié par hash et récupérable sous permission dédiée avec une clé Fernet distincte. Le code est visible pendant la saisie, sans longueur minimale imposée. Inscriptions activables/désactivables. Code non généré automatiquement et non individuel. Conserver la limitation de débit, les permissions et CSRF.

## Calendrier et jeu
- AdventCalendar : année unique, titre, description, dates/heures de début et fin, inscriptions ouvertes, publication, clôture définitive.
- AdventDay : 24 cases créées automatiquement à la création d'une édition dans l'admin ; numéro unique par édition, titre, consigne, image, type texte/QCU/QCM, dates/heures propres, points maximum de référence, réponse attendue, explication et notes de correction privées.
- AnswerChoice : propositions ordonnées, indication de bonne réponse réservée à l'administration avant fermeture.
- PlayerSeason : participation volontaire à chaque édition ; inscription tardive possible si ouverte et avant la fin.
- Une tentative gratuite par énigme ; tentatives supplémentaires via boutique. Seule la dernière tentative compte. Validation entièrement manuelle, y compris QCU/QCM. Points visibles dès correction. Tous les participants peuvent consulter la solution après fermeture, même sans réponse. Ne jamais révéler les solutions ou notes privées prématurément.
- Images d'énigmes 16:9 importées depuis PowerPoint via admin, responsives. Prévoir un accès média protégé ; ne pas exposer MEDIA_ROOT publiquement.
- Fin de jeu : réponses et boutique fermées ; corrections encore possibles avant clôture définitive. Classement annuel figé à la clôture. Archives consultables. Empêcher les mutations après clôture via les futurs services, pas uniquement via admin.
- Score et solde dépensable distincts : gains augmentent les deux, achats diminuent seulement le solde. Historique des réponses et transactions par joueur et édition dans l'admin. Bonus manuels pour Easter eggs et défis physiques non dangereux. Boutique future avec bonus/malus paramétrables, cible choisie ou aléatoire selon objet. Prévoir inventaire, limites, effets actifs et journal des transactions. Les règles de solde négatif et de remplacement des points lors d'une nouvelle tentative restent à confirmer.

## Direction artistique validée
Calendrier rectangulaire 1200 x 800, pavage de 24 rectangles de tailles variées, numéros mélangés. Même disposition pour tous les joueurs d'une édition. Génération déterministe par graine. À terme sauvegarder les coordonnées et compositions réellement générées, autoriser la régénération avant première publication puis figer la disposition. Persistance et gel restent à implémenter.
Style Noël vintage, chaleureux, dessins SVG détaillés, mats, sans reflets ni gradients brillants. Pas d'images WebP pour les façades. Encadrements variés (floraux, gravés, brodés, simples, ou aucun). Séparer géométrie, composition graphique et animation d'ouverture (porte, cadeau, glissement, etc. à décider plus tard).

Palette exacte et thèmes :
- Ivoire #F5E9D2 (7) : holly_paper, snowy_chalet, nutcracker, christmas_wreath, striped_paper, winter_village, christmas_embroidery.
- Or antique #C9A45C (5) : christmas_bells, christmas_ornaments, christmas_clock, star_paper, rocking_horse.
- Vert sapin #153C2C (4) : enchanted_forest, winter_botanical, pine_cones, mistletoe.
- Bordeaux #68252F (4) : poinsettias, tartan_paper, candlelight, gingerbread_house.
- Bleu nuit #182C43 (4) : starry_night, christmas_sleigh, snowflakes, winter_reindeer.
Couleurs secondaires sauge, brun, champagne. Un thème unique par case. Conserver la répartition exacte.

## Architecture graphique actuelle (à vérifier dans le dépôt)
- games/layout.py : pavage, graines, dimensions, numéros ; version de layout 4 proposée.
- games/design/constants.py : palettes, thèmes, DESIGN_VERSION (3 proposé).
- games/design/geometry.py : classification des proportions, marges, coordonnées relatives.
- games/design/generator.py : attribution déterministe des thèmes, assemblage des cellules.
- games/design/compositions.py : dispatch vers les compositions spécialisées.
- games/design/decorations.py : make_box, boxes_overlap, box_is_inside, place_stars déterministe.
- games/design/themes/forest.py et bells.py : compositions spécialisées proposées.
- templates/games/components/cell_face.html : SVG commun, fond mat, mode full_face pour compositions spécialisées.
- templates/games/components/artwork/ : forest.html, bells.html, holly_paper.html, poinsettias.html, starry_night.html.
- templates/games/components/ornaments/floral_corner.html et decorations/{botanical_branch,gifts,star}.html : éléments réutilisables.
- static/css/calendar.css et cells.css : plateau responsive, cellules positionnées en pourcentages. Attention aux sélecteurs SVG génériques qui peuvent affecter les SVG imbriqués. Désactiver la localisation des nombres dans les coordonnées SVG.
- Aperçu réservé au staff : /calendar/preview/?seed=2026 ; essayer aussi 42, 12345, 2412.

## Règles de composition adaptative
Ne jamais déformer le dessin principal ni changer sa silhouette pour remplir une case. Le redimensionner uniformément. Ajouter des détails secondaires dans les espaces libres selon les proportions. Réserver des zones pour le numéro, l'illustration et les ornements. Les éléments d'une même scène sont ancrés les uns aux autres, avec chevauchement intentionnel autorisé : cadeaux au pied du sapin, ruban attaché aux cloches. Les décorations indépendantes évitent les collisions. Ne pas surcharger. Tester les formats carrés, verticaux, horizontaux et extrêmes. Préserver les tracés SVG déjà validés.

## État d'avancement et prochaine étape
Authentification, administration et génération du calendrier de prévisualisation fonctionnaient selon les confirmations précédentes. La forêt enchantée a été développée avec sapin fixe, triple cadre, coins floraux, étoiles, branches et cadeaux. Une correction a été proposée pour ancrer les cadeaux au sapin (y = tree.y + 70 * tree.scale, échelle relative) au lieu du bas de la case. Les cloches anciennes ont ensuite été proposées : deux cloches gravées mates et ruban bordeaux, ornements bruns, branches adaptatives. Leur intégration effective et leurs tests restent à vérifier dans le dépôt. Vérifier notamment les limites réelles des décorations, les collisions et la présence des branches attendues. Ne pas considérer les aperçus de conversation comme des tests de rendu.
Prochaine composition après validation des cloches : papier cadeau au houx, fond ivoire mat, motif répétitif de feuilles vert sauge et baies rouges, sans cadre, numéro dans un médaillon central. Puis poinsettias et nuit étoilée, et les 19 autres thèmes. Ne pas développer tous les thèmes d'un coup sans validation visuelle.

## Vérifications techniques futures
Tester la robustesse du pavage sur de nombreuses graines (le découpage récursif peut manquer de rectangles divisibles). Vérifier les contraintes de dates, permissions, inscriptions, visibilité des solutions, unicité des participations. Prévoir transactions atomiques pour soumissions, corrections et achats. Ne pas modifier les règles métier non validées pendant une étape purement graphique.
## Workspace restrictions

- Work exclusively within Christmas_Website.
- Do not inspect unrelated directories.
- Do not modify files outside the project.
- Do not read or expose .env secrets.
- Do not modify Windows system settings.
- Ask before installing dependencies.
- Ask before deleting files.
- Ask before running Git push.
- Never commit secrets or credentials.
