# Rouge Encre

Thème GNOME 51 en deux variantes, claire et sombre, tiré de l'image de référence
`dragon.png` : papier de riz, encre noire, dragon anthracite et volutes rouges.

- GTK 4 / libadwaita (applications modernes)
- GTK 3 (applications legacy)
- GNOME Shell (barre, vue d'ensemble, notifications, menus, dialogues, écran de verrouillage)

Testé sur : GNOME Shell 51.2, GTK 4.24.2, libadwaita 1.10.0, GTK 3.24.52 (Fedora 45).

## Prérequis

- Python 3 (pour `build.py` et `install.sh`, sans dépendance externe)
- `gresource` (paquet `glib2`), pour extraire la base GNOME Shell au moment du build
- `gsettings` (pour la bascule automatique)
- Facultatif, outils de développement seulement :
  - Pillow, pour `tools/sample_palette.py`
  - PyGObject et GTK 4, pour `tools/check_gtk4_css.py`

## Arborescence

```
rouge-encre/
├── README.md              # ce fichier
├── palette.json           # source unique des couleurs, contrôles de contraste
├── build.py               # génère les CSS depuis palette.json (refuse si un contraste échoue)
├── install.sh             # installe, sauvegarde l'existant, désinstalle
├── install-gdm.sh         # écran de connexion (root), désinstalle avec --uninstall
├── gdm/
│   ├── gnome-shell-dark.css   # variante sombre pour l'écran de connexion
│   ├── extension/             # disposition macOS et verre dépoli (écrite à la main)
│   └── fond                   # copie du fond d'écran
├── gtk-4.0/
│   ├── gtk.css            # variante claire
│   └── gtk-dark.css       # variante sombre
├── gtk-3.0/
│   ├── gtk.css
│   └── gtk-dark.css
├── gnome-shell/
│   ├── gnome-shell.css        # variante claire (thème « RougeEncre »)
│   └── dark/gnome-shell.css   # variante sombre (thème « RougeEncre-Dark »)
├── scripts/
│   └── rouge-encre-scheme # bascule clair/sombre selon color-scheme
└── tools/
    ├── sample_palette.py  # échantillonnage de l'image source
    └── check_gtk4_css.py  # validation GTK 4 (parsing et couleurs résolues)
```

Les fichiers CSS sont générés : ne pas les éditer à la main, modifier `palette.json`
ou `build.py`, puis lancer `python3 build.py`.

## Palette

### Méthode

1. `tools/sample_palette.py` regroupe les pixels de `dragon.png` par classes de
   luminosité et de saturation (papier, ombres, encre, dragon, lavis, trois rouges, sceaux)
   et prend la médiane de chaque classe.
2. Les valeurs mesurées sont reprises dans `palette.json` (champ `sampled`).
   Quand une valeur mesurée ne convient pas, elle est retouchée et le choix est noté
   dans `notes`.
3. `build.py` vérifie les contrastes WCAG de chaque couple texte/fond et de chaque
   bordure de contrôle. Si un couple est sous son seuil, rien n'est généré.

### Écarts avec les estimations du prompt

| Rôle | Estimé | Mesuré / retenu | Raison |
|---|---|---|---|
| Papier | `#EFEBE3` | `#EDE7D8` | mesuré |
| Dragon | `#2B2C30` | `#343132` | mesuré |
| Rouge accent | `#D6121F` | `#BD2C32` (clair) | mesuré ; `#D6121F` gardé pour les états pressés sombres |
| Rouge brique (sceaux) | `#B3261E` | `#AC2B30` | mesuré |
| Gris de lavis | `#5C5E65` | `#868278` mesuré, trop clair pour du texte : `#5C5E65` retenu pour le texte secondaire | contraste |
| Bordure de contrôle | — | `#8A8474` (clair), `#6E7079` (sombre) | 3:1 pour WCAG 1.4.11 |
| Accent sombre | `#FF3B3B` | `#FF3B3B` | imposé par le prompt |
| Succès, avertissement | — | sauge et ocre ajoutés | absents de l'image |

## Variables libadwaita

Les noms ont été relevés dans la bibliothèque installée
(`/usr/lib64/libadwaita-1.so.0`, libadwaita 1.10.0). Les variables `theme_*`
(héritage GTK 3 et anciennes applications) sont aussi surchargées.

Aucune variable libadwaita du prompt n'a été supprimée dans la 1.10.0. Les
couleurs de palette (`blue_1`… `yellow_5`) ne sont pas surchargées : elles ne
sont pas utilisées directement par les widgets.

Valeurs opaques de base. Les surfaces translucides (voir *Transparence et flou*) reçoivent
le même rôle avec leur opacité : `@headerbar_bg_color` est par exemple `rgba(237, 231, 216, 0.78)`
en clair.

| Variable libadwaita | Claire | Sombre |
|---|---|---|
| `@window_bg_color` | `#EDE7D8` | `#121214` |
| `@window_fg_color` | `#171519` | `#EFEBE3` |
| `@view_bg_color` | `#F7F4EE` | `#1C1D21` |
| `@view_fg_color` | `#171519` | `#EFEBE3` |
| `@headerbar_bg_color` | `#EDE7D8` | `#1C1D21` |
| `@headerbar_fg_color` | `#171519` | `#EFEBE3` |
| `@headerbar_border_color` | `#CBC4B5` | `#34353B` |
| `@headerbar_backdrop_color` | `#EDE7D8` | `#121214` |
| `@headerbar_shade_color` | `rgba(23, 21, 25, 0.08)` | `rgba(0, 0, 0, 0.30)` |
| `@headerbar_darker_shade_color` | `rgba(23, 21, 25, 0.16)` | `rgba(0, 0, 0, 0.50)` |
| `@sidebar_bg_color` | `#E6E0D0` | `#17181B` |
| `@sidebar_fg_color` | `#171519` | `#EFEBE3` |
| `@sidebar_backdrop_color` | `#E6E0D0` | `#17181B` |
| `@sidebar_border_color` | `#CBC4B5` | `#34353B` |
| `@sidebar_shade_color` | `rgba(23, 21, 25, 0.08)` | `rgba(0, 0, 0, 0.30)` |
| `@secondary_sidebar_bg_color` | `#E6E0D0` | `#17181B` |
| `@secondary_sidebar_fg_color` | `#171519` | `#EFEBE3` |
| `@secondary_sidebar_backdrop_color` | `#E6E0D0` | `#17181B` |
| `@secondary_sidebar_border_color` | `#CBC4B5` | `#34353B` |
| `@secondary_sidebar_shade_color` | `rgba(23, 21, 25, 0.08)` | `rgba(0, 0, 0, 0.30)` |
| `@card_bg_color` | `#F7F4EE` | `#25262B` |
| `@card_fg_color` | `#171519` | `#EFEBE3` |
| `@card_shade_color` | `rgba(23, 21, 25, 0.08)` | `rgba(0, 0, 0, 0.30)` |
| `@dialog_bg_color` | `#F7F4EE` | `#25262B` |
| `@dialog_fg_color` | `#171519` | `#EFEBE3` |
| `@popover_bg_color` | `#F7F4EE` | `#25262B` |
| `@popover_fg_color` | `#171519` | `#EFEBE3` |
| `@popover_shade_color` | `rgba(23, 21, 25, 0.08)` | `rgba(0, 0, 0, 0.30)` |
| `@thumbnail_bg_color` | `#F7F4EE` | `#1C1D21` |
| `@thumbnail_fg_color` | `#171519` | `#EFEBE3` |
| `@shade_color` | `rgba(23, 21, 25, 0.08)` | `rgba(0, 0, 0, 0.30)` |
| `@scrollbar_outline_color` | `#F7F4EE` | `#1C1D21` |
| `@accent_bg_color` | suit l'accentuation GNOME (libadwaita) | suit l'accentuation GNOME |
| `@accent_fg_color` | suit l'accentuation GNOME | suit l'accentuation GNOME |
| `@accent_color` | suit l'accentuation GNOME | suit l'accentuation GNOME |

Les accents suivent le réglage d'accentuation GNOME en GTK 4 / libadwaita (les rôles `rouge_*` en dérivent) et dans GNOME Shell (`-st-accent-color`). Les valeurs `#BD2C32` (clair) et `#FF3B3B` (sombre) de `palette.json` ne servent plus qu'aux contrôles de contraste et au GTK 3. GTK 3 n'a pas d'accentuation système : ses boutons restent rouges.
| `@destructive_bg_color` | `#8E0A14` | `#D6121F` |
| `@destructive_fg_color` | `#FFFFFF` | `#FFFFFF` |
| `@destructive_color` | `#AC2B30` | `#FF6B6B` |
| `@success_bg_color` | `#3E6B57` | `#5FA58A` |
| `@success_fg_color` | `#FFFFFF` | `#121214` |
| `@success_color` | `#3E6B57` | `#5FA58A` |
| `@warning_bg_color` | `#D9A23A` | `#E0A526` |
| `@warning_fg_color` | `#171519` | `#121214` |
| `@warning_color` | `#7A5300` | `#E0A526` |
| `@error_bg_color` | `#AC2B30` | `#D6121F` |
| `@error_fg_color` | `#FFFFFF` | `#FFFFFF` |
| `@error_color` | `#AC2B30` | `#FF6B6B` |
| `@borders` | `#8A8474` | `#6E7079` |
| `@unfocused_borders` | `#CBC4B5` | `#34353B` |
| `@insensitive_bg_color` | `#F7F4EE` | `#1C1D21` |
| `@insensitive_fg_color` | `#8A8D94` | `#73757D` |
| `@insensitive_base_color` | `#F7F4EE` | `#1C1D21` |
| `@unfocused_insensitive_color` | `#8A8D94` | `#73757D` |
| `@theme_bg_color` | `#EDE7D8` | `#121214` |
| `@theme_fg_color` | `#171519` | `#EFEBE3` |
| `@theme_base_color` | `#F7F4EE` | `#1C1D21` |
| `@theme_text_color` | `#171519` | `#EFEBE3` |
| `@theme_selected_bg_color` | `#BD2C32` | `#FF3B3B` |
| `@theme_selected_fg_color` | `#FFFFFF` | `#121214` |
| `@theme_unfocused_bg_color` | `#EDE7D8` | `#121214` |
| `@theme_unfocused_fg_color` | `#171519` | `#EFEBE3` |
| `@theme_unfocused_base_color` | `#F7F4EE` | `#1C1D21` |
| `@theme_unfocused_text_color` | `#171519` | `#EFEBE3` |
| `@theme_unfocused_selected_bg_color` | `#BD2C32` | `#FF3B3B` |
| `@theme_unfocused_selected_fg_color` | `#FFFFFF` | `#121214` |

Variables propres au thème, disponibles dans les CSS : `@rouge_soft`, `@rouge_glow`,
`@rouge_focus_ring`, `@rouge_pressed`.

## Transparence et flou

Réglages dans `palette.json` (`transparency` et `blur_px`), puis `python3 build.py`.

| Surface | Claire (opacité) | Sombre (opacité) |
|---|---|---|
| Fond de fenêtre | 0,92 | 0,90 |
| En-tête / barre supérieure | 0,78 | 0,72 |
| Barre latérale | 0,72 | 0,66 |
| Vues et listes | 0,90 | 0,88 |
| Cartes, popovers, menus, notifications | 0,86 | 0,82 |

- **GTK 4 / libadwaita** : les surfaces sont translucides, et un flou de 24 px
  (`backdrop-filter`) est appliqué aux en-têtes et aux popovers. Vérifié : avec le thème,
  l'arbre de rendu GTK contient un nœud de flou ; sans la règle, il n'y en a aucun. Ce flou
  ne porte que sur ce que la fenêtre a déjà peint derrière la surface : il ne floute **pas**
  le bureau ni le fond d'écran. Le rendu à l'écran n'a pas été regardé.
- **GTK 3** : translucidité seulement (pas de flou dans GTK 3).
- **GNOME Shell** : barre, menus, vue d'ensemble, notifications et dialogues sont translucides.
  Le CSS de Shell n'accepte pas de flou. Le flou des fenêtres passe par l'extension locale
  `transparent-blur@local`, qui floute les fenêtres dont l'opacité est inférieure à 100 %. Elle
  ne couvre pas la barre ni les menus.
- **Écran de verrouillage** : volontairement opaque, pour ne pas laisser voir les fenêtres
  derrière lui.
- Les contrastes sont calculés sur la surface translucide composée sur le fond opaque : c'est
  le cas le plus défavorable, sans fond d'écran connu.

## Contraste

`build.py` affiche chaque contrôle. Résultat au moment de la génération :

- texte principal, secondaire et sur boutons : au moins 4,5:1 dans les deux variantes
  (le plus bas est 4,76:1, liens sur vue sombre) ;
- messages d'erreur, de succès et d'avertissement en texte : au moins 5,4:1 ;
- bordures de contrôle et curseurs : au moins 3:1 (WCAG 1.4.11) ;
- texte désactivé : 3,0:1 minimum, seuil indicatif (WCAG l'exempte).

## Installation

```bash
cd rouge-encre
python3 build.py                 # optionnel : régénère les CSS depuis palette.json
./install.sh                     # installe (demande confirmation)
./install.sh --watch             # idem + service qui suit color-scheme
```

Ce que fait `install.sh` :

- sauvegarde dans `$XDG_STATE_HOME/rouge-encre/backup/<horodatage>/` tout fichier existant
  à remplacer, avant d'écrire ;
- copie les variantes dans `$XDG_DATA_HOME/rouge-encre/` ;
- installe les thèmes Shell dans `$XDG_DATA_HOME/themes/RougeEncre` et
  `$XDG_DATA_HOME/themes/RougeEncre-Dark` ;
- installe `rouge-encre-scheme` dans `$XDG_BIN_HOME` (par défaut `~/.local/bin`) ;
- pose des liens symboliques `~/.config/gtk-{3,4}.0/gtk.css` vers la variante active ;
- consigne tout dans `$XDG_STATE_HOME/rouge-encre/manifest.txt`.

**Attention :** si `~/.config/gtk-4.0/gtk.css` est géré par un autre outil (synchronisation
de thème, par exemple), il est sauvegardé et remplacé par un lien. L'outil qui le gère
doit alors être désactivé, sinon il recréera un fichier. Le fichier d'origine est
restauré à la désinstallation.

### Désinstallation

```bash
./install.sh --uninstall         # retire les éléments installés et restaure les sauvegardes
```

## Écran de connexion (GDM)

```bash
sudo ./install-gdm.sh              # installe, visible au prochain démarrage
sudo ./install-gdm.sh --uninstall  # revient au thème d'origine
```

- Le script copie `gdm/gnome-shell-dark.css` dans `/usr/local/share/rouge-encre/gdm/` et ajoute
  `/etc/systemd/user/org.gnome.Shell@gdm.service.d/rouge-encre.conf`, qui le fait lire par
  l'écran de connexion seulement. Aucun fichier de GNOME n'est modifié.
- Il installe aussi l'extension `rouge-encre-gdm@local` dans `/usr/local/share/gnome-shell/extensions/`
  et l'active par `/etc/dconf/db/gdm.d/90-rouge-encre`, pour l'écran de connexion seulement.
- Sur Arch et CachyOS, le profil dconf de GDM ignore `/etc/dconf/db/gdm.d`. Le script crée alors
  `/etc/dconf/profile/gdm`, retiré par `--uninstall`. Sur Fedora, rien n'est créé.
- Le fond est une copie de ton fond d'écran, prise par `build.py`. **Après un changement de fond
  d'écran**, relancer `python3 build.py` puis `sudo ./install-gdm.sh`.
- Le CSS contient la base de GNOME Shell. **Après une mise à jour de GNOME Shell**, relancer
  `python3 build.py` puis `sudo ./install-gdm.sh`.
- L'extension est déclarée pour GNOME 51. Avec une autre version majeure, elle n'est pas chargée et
  l'écran de connexion garde le thème CSS seul (panneaux opaques centrés).
- Si l'écran de connexion pose problème : ouvrir une console (Ctrl+Alt+F3), se connecter,
  lancer `sudo ./install-gdm.sh --uninstall` depuis ce dossier, puis redémarrer.

### Disposition de type macOS

- Grande horloge et date en haut ; avatar, nom et mot de passe en bas ; utilisateurs côte à côte.
  L'horloge de la barre et le logo de la distribution sont masqués.
- Champ, boutons, avatar sans photo et menus sont en verre dépoli. Le CSS du Shell n'a pas de flou et
  `Shell.BlurEffect` n'arrondit pas les coins : l'extension floute une copie du fond d'écran, et chaque
  élément en affiche la portion située derrière lui.
- Réglages dans `palette.json`, clé `glass` (`opacity`, `blur_px`, et `clock_opacity` pour la date
  et l'heure). `build.py` refuse une opacité qui
  rendrait le texte illisible sur un fond blanc.
- Le texte posé sur le fond passe en encre ou en papier selon la clarté de l'image à cet endroit.
- En contraste élevé, l'extension se retire et laisse l'écran de GNOME.

## Bascule clair / sombre

```bash
gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark'
gsettings set org.gnome.desktop.interface color-scheme 'default'
```

Puis :

```bash
rouge-encre-scheme status        # réglage GNOME et variante active
rouge-encre-scheme dark          # force la variante sombre
rouge-encre-scheme light         # force la variante claire
rouge-encre-scheme watch         # suit color-scheme en continu
```

`rouge-encre-scheme` bascule GTK 3, GTK 4 et, si l'extension User Themes est active,
le thème Shell (`RougeEncre` ou `RougeEncre-Dark`).

Le mécanisme passe par des liens symboliques, et non par `@media`. Un test a montré que
GTK 4.24 n'évalue pas `@media (prefers-color-scheme)` dans un CSS utilisateur, alors que
libadwaita l'utilise dans son propre CSS. Un fichier unique ne peut donc pas suivre le
réglage à lui seul.

## Boutons de fenêtre en points (Mutter)

Les fenêtres décorées par Mutter utilisent le thème `RougeEncre`, dans `~/.themes/RougeEncre/metacity-1`.
Il reprend la structure de `Space-transparency` et remplace seulement les boutons close, minimize,
maximize et unmaximize par des points (accent, ocre, sauge). Les couleurs viennent de `palette.json`.

- Régénérer : `python3 tools/make_wm_buttons.py ~/.themes/Space-transparency/metacity-1 ~/.themes/RougeEncre/metacity-1`
- Appliquer : `gsettings set org.gnome.desktop.wm.preferences theme 'RougeEncre'`
- Revenir : `gsettings set org.gnome.desktop.wm.preferences theme 'Space-transparency'`

## Tests

### 1. Contrôle des contrastes et génération

```bash
python3 build.py --check         # contrastes seulement
python3 build.py                 # contrôle puis génération des deux variantes
```

### 2. Validation GTK 4

```bash
python3 tools/check_gtk4_css.py gtk-4.0/gtk.css gtk-4.0/gtk-dark.css
```

Doit afficher « aucune erreur » pour chaque fichier et les couleurs attendues.

### 3. Application GTK 4 / libadwaita

Après `rouge-encre-scheme dark`, ouvrir par exemple Réglages ou Fichiers (Nautilus) :
fond sombre `#121214`, liste `#1C1D21`, boutons suggérés rouge `#FF3B3B`.
Après `rouge-encre-scheme light` (et relance de l'application) : papier `#EDE7D8`, accent `#BD2C32`.

### 4. Application GTK 3

Ouvrir une application GTK 3 (par exemple `gtk3-demo`), après une bascule : bouton suggéré
et liserés d'en-tête en rouge, couleurs de base selon la variante.

### 5. Overview et barre (GNOME Shell)

1. Activer l'extension **User Themes** (extensions.gnome.org ou le gestionnaire d'extensions).
2. Choisir `RougeEncre` ou `RougeEncre-Dark` dans l'onglet *User Themes* des réglages de
   l'extension, ou :
   ```bash
   gsettings set org.gnome.shell.extensions.user-theme name 'RougeEncre-Dark'
   ```
3. Ouvrir l'overview (touche Super) : fond de la vue d'ensemble, barre supérieure avec
   liseré rouge, menu système, notifications.

## Limites connues

Ce qui n'est **pas** couvert, ou pas vérifié ici :

- **Rendu visuel non vérifié.** Les couleurs résolues ont été vérifiées avec GTK 4 et
  GTK 3, et le CSS GNOME Shell est équilibré et ne contient que des sélecteurs présents
  dans la base 51.2. Aucun rendu réel de l'overview, de la barre ou de l'écran de
  verrouillage n'a été observé.
- **Bascule GNOME Shell.** Le thème Shell ne suit pas `color-scheme` tout seul : il faut
  l'extension User Themes et `rouge-encre-scheme watch` (ou `--watch`).
- **Applications déjà ouvertes.** Il n'a pas été vérifié qu'une application GTK en cours
  recharge `gtk.css` après une bascule : relancer l'application si besoin.
- **libadwaita et CSS utilisateur.** Les variables sont surchargées dans
  `~/.config/gtk-4.0/gtk.css`. libadwaita le permet, mais ce n'est pas une API garantie.
  Une future version pourrait renommer une variable : vérifier avec
  `strings /usr/lib64/libadwaita-1.so.0 | grep define-color`.
- **Applications Flatpak** : accès en lecture seule accordé à toutes les applications Flatpak
  de l'utilisateur :
  ```bash
  flatpak override --user --filesystem=xdg-config/gtk-4.0:ro --filesystem=xdg-config/gtk-3.0:ro --filesystem=xdg-data/rouge-encre:ro
  ```
  Vérifié depuis un bac à sable Flatpak : le lien et la variante sombre sont lisibles. Le rendu
  dans une application précise n'a pas été regardé. Pour annuler :
  `flatpak override --user --nofilesystem=xdg-config/gtk-4.0 --nofilesystem=xdg-config/gtk-3.0 --nofilesystem=xdg-data/rouge-encre`.
- **Widgets à couleurs codées en dur.** Qt, Electron, les pages web et les applications
  qui dessinent leurs propres couleurs ne suivent pas le thème.
- **Dash-to-Dock** et les autres extensions Shell ne sont pas stylées. Le dock intégré à
  l'overview est touché par les surcharges `.dash-background`, mais ce n'a pas été vérifié
  à l'écran.
- **Menus et onglets** ne sont stylés qu'à travers les variables et une dizaine de règles.
  Un menu ou un onglet peut garder un aspect libadwaita par défaut.
- **Fond d'écran non fourni.** La licence de l'image source n'est pas connue ; l'image
  n'est pas distribuée avec le thème. Elle peut servir de fond si vous en avez le droit.
- **Variante « encre » de l'en-tête** (en-tête en encre noire) non implémentée : seule la
  variante papier avec liseré rouge l'est.
- **Base GNOME Shell extraite à la génération.** Le CSS Shell reprend le CSS par défaut
  installé (GPL-2.0 ou ultérieure) au moment du build. Après une mise à jour de GNOME, relancer
  `python3 build.py` ; `build.py` affiche les sélecteurs absents de la nouvelle base.
- **Flou de la barre et des menus Shell** non fourni : il faudrait étendre
  `transparent-blur@local`, qui ne traite aujourd'hui que les fenêtres.
- **GTK_THEME non utilisé** pour GTK 3 : le thème passe par `~/.config/gtk-3.0/gtk.css`,
  qui est lu sans variable d'environnement.

## Licence

[0BSD](LICENSE) : utilisation, modification et redistribution libres, sans condition.

Exception : `gnome-shell/gnome-shell.css`, `gnome-shell/dark/gnome-shell.css` et
`gdm/gnome-shell-dark.css` reprennent la feuille de style de GNOME Shell. Ils sont donc sous
[GPL-2.0](LICENSE.GPL-2.0) ou ultérieure, comme elle.
