// Rouge Encre : écran de connexion GDM de type macOS.
//
// - grande horloge en haut, utilisateur et mot de passe en bas ;
// - verre dépoli : le CSS du Shell n'a pas de flou, et Shell.BlurEffect ne sait pas arrondir les
//   coins. On floute donc une copie du fond d'écran une fois, puis chaque élément en affiche la
//   portion située derrière lui ;
// - texte encre ou papier selon la clarté du fond à cet endroit.
//
// Couleurs et tailles : gnome-shell-dark.css (généré par build.py), classe .rouge-encre-macos.
// L'extension ne touche pas à l'authentification. Si elle échoue, elle se retire et l'écran de
// connexion garde le thème CSS seul.

import Clutter from 'gi://Clutter';
import GdkPixbuf from 'gi://GdkPixbuf';
import GLib from 'gi://GLib';
import GnomeDesktop from 'gi://GnomeDesktop';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Layout from 'resource:///org/gnome/shell/ui/layout.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ScreenShield} from 'resource:///org/gnome/shell/ui/screenShield.js';

const FOND = '/org/gnome/shell/theme/fond';
const REDUCTION = 8;            // le flou est calculé sur une image 8 fois plus petite
const SATURATION = 1.5;         // couleurs ravivées sous le verre, comme sur macOS
const LIGNE_IDENTITE = 0.80;    // bas du nom d'utilisateur, en fraction de la hauteur
const HAUT_HORLOGE = 0.085;
const MARGE_BAS = 24;
const DUREE = 250;

/** Copie floutée du fond d'écran, découpée derrière chaque élément suivi. */
class Verre {
    constructor() {
        this._elements = new Map();
        this._later = 0;
        this._url = null;
        this._pixels = null;
    }

    /** Prépare l'image floutée pour le moniteur, teintée par `teinte` (Cogl.Color). */
    preparer(moniteur, teinte, rayon) {
        this._moniteur = moniteur;
        this._url = null;
        this._pixels = null;

        let source;
        try {
            source = GdkPixbuf.Pixbuf.new_from_resource(FOND);
        } catch {
            return; // pas de fond d'écran : le CSS donne une couleur unie
        }

        // Même cadrage que « background-size: cover »
        const echelle = Math.max(moniteur.width / source.width, moniteur.height / source.height);
        const largeur = Math.min(source.width, Math.round(moniteur.width / echelle));
        const hauteur = Math.min(source.height, Math.round(moniteur.height / echelle));
        const cadre = source.new_subpixbuf(
            Math.floor((source.width - largeur) / 2),
            Math.floor((source.height - hauteur) / 2),
            largeur, hauteur);

        const l = Math.max(1, Math.round(moniteur.width / REDUCTION));
        const h = Math.max(1, Math.round(moniteur.height / REDUCTION));
        const petit = cadre.scale_simple(l, h, GdkPixbuf.InterpType.BILINEAR);
        const canaux = petit.n_channels;
        const pas = petit.rowstride;
        const brut = petit.get_pixels();

        let image = new Float32Array(l * h * 3);
        for (let y = 0; y < h; y++) {
            for (let x = 0; x < l; x++) {
                for (let c = 0; c < 3; c++)
                    image[(y * l + x) * 3 + c] = brut[y * pas + x * canaux + c];
            }
        }
        this._pixels = {image, l, h};

        // Trois flous de boîte successifs approchent un flou gaussien
        const r = Math.max(1, Math.round(rayon / REDUCTION));
        for (let i = 0; i < 3; i++) {
            image = flouBoite(image, l, h, r, true);
            image = flouBoite(image, l, h, r, false);
        }

        const a = teinte.alpha / 255;
        const encre = [teinte.red, teinte.green, teinte.blue];
        const sortie = new Uint8Array(l * h * 3);
        for (let i = 0; i < l * h; i++) {
            const [rouge, vert, bleu] = image.subarray(i * 3, i * 3 + 3);
            const gris = 0.2126 * rouge + 0.7152 * vert + 0.0722 * bleu;
            for (let c = 0; c < 3; c++) {
                const vif = Math.min(255, Math.max(0, gris + (image[i * 3 + c] - gris) * SATURATION));
                sortie[i * 3 + c] = Math.round(vif * (1 - a) + encre[c] * a);
            }
        }
        const chemin = GLib.build_filenamev([GLib.get_user_runtime_dir(),
            `rouge-encre-verre-${moniteur.width}x${moniteur.height}.png`]);
        GdkPixbuf.Pixbuf.new_from_bytes(new GLib.Bytes(sortie),
            GdkPixbuf.Colorspace.RGB, false, 8, l, h, l * 3).savev(chemin, 'png', [], []);
        this._url = GLib.filename_to_uri(chemin, null);
    }

    /** Vrai si le fond est clair dans la zone (fractions du moniteur) : il faut un texte sombre. */
    estClair(x1, y1, x2, y2) {
        if (!this._pixels)
            return false;
        const {image, l, h} = this._pixels;
        let somme = 0, n = 0;
        for (let y = Math.floor(y1 * h); y < Math.min(h, Math.ceil(y2 * h)); y++) {
            for (let x = Math.floor(x1 * l); x < Math.min(l, Math.ceil(x2 * l)); x++) {
                const i = (y * l + x) * 3;
                somme += 0.2126 * lineaire(image[i]) + 0.7152 * lineaire(image[i + 1]) +
                    0.0722 * lineaire(image[i + 2]);
                n++;
            }
        }
        return n > 0 && somme / n > 0.18;
    }

    suivre(acteur, complement = '') {
        if (this._elements.has(acteur))
            return;
        this._elements.set(acteur, {initial: acteur.style, complement});
        acteur.connectObject(
            'notify::allocation', () => this.actualiser(),
            'notify::mapped', () => this.actualiser(),
            'destroy', () => this._elements.delete(acteur), this);
        this.actualiser();
    }

    /** Recale les portions d'image à la prochaine image affichée. */
    actualiser() {
        if (this._later)
            return;
        this._later = global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
            this._later = 0;
            this._recaler();
            return GLib.SOURCE_REMOVE;
        });
    }

    _recaler() {
        const {scaleFactor} = St.ThemeContext.get_for_stage(global.stage);
        for (const [acteur, {initial, complement}] of this._elements) {
            if (!acteur.mapped)
                continue;
            let style = initial;
            if (this._url) {
                const [x, y] = acteur.get_transformed_position();
                if (!Number.isFinite(x) || !Number.isFinite(y))
                    continue;
                const px = v => `${Math.round(v / scaleFactor)}px`;
                style = `background-image: url("${this._url}"); ` +
                    `background-size: ${px(this._moniteur.width)} ${px(this._moniteur.height)}; ` +
                    `background-position: ${px(this._moniteur.x - x)} ${px(this._moniteur.y - y)}; ${complement}`;
            }
            if (acteur.style !== style)
                acteur.style = style;
        }
    }

    detruire() {
        if (this._later)
            global.compositor.get_laters().remove(this._later);
        this._later = 0;
        for (const [acteur, {initial}] of this._elements) {
            acteur.disconnectObject(this);
            acteur.style = initial;
        }
        this._elements.clear();
    }
}

function lineaire(v) {
    v /= 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
}

function flouBoite(source, l, h, r, horizontal) {
    const cible = new Float32Array(source.length);
    const [n, lignes, pas, saut] = horizontal ? [l, h, 3, l * 3] : [h, l, l * 3, 3];
    const taille = 2 * r + 1;
    for (let j = 0; j < lignes; j++) {
        for (let c = 0; c < 3; c++) {
            const base = j * saut + c;
            const lire = i => source[base + Math.min(n - 1, Math.max(0, i)) * pas];
            let somme = 0;
            for (let i = -r; i <= r; i++)
                somme += lire(i);
            for (let i = 0; i < n; i++) {
                cible[base + i * pas] = somme / taille;
                somme += lire(i + r + 1) - lire(i - r);
            }
        }
    }
    return cible;
}

/** Transforme le dialogue de connexion existant, et sait tout remettre en place. */
class EcranMacos {
    constructor(dialogue) {
        this._d = dialogue;
        this._verre = new Verre();
        this._annuler = [];
        try {
            this._construire();
        } catch (e) {
            this.detruire();
            throw e;
        }
    }

    _construire() {
        const d = this._d;

        this._classe(d, 'rouge-encre-macos');
        this._classe(Main.panel, 'rouge-encre-macos');

        // L'horloge de la barre ferait doublon
        const dateBarre = Main.panel.statusArea.dateMenu?.container;
        if (dateBarre?.visible) {
            dateBarre.hide();
            this._annuler.push(() => dateBarre.show());
        }

        this._creerHorloge();
        this._placer();
        this._adapterListe();

        const invite = d._authPrompt;
        [invite._textEntry, invite._passwordEntry, invite.cancelButton, invite._authButton,
            d._notListedButton, d._a11yMenuButton, d._authMenuButton, d._bannerLabel]
            .filter(a => a instanceof St.Widget)
            .forEach(a => this._verre.suivre(a));
        // Avec une image de fond, le Shell dessine l'ombre des menus en rectangle : on la retire
        [d._a11yMenuButton._menu?.box, d._authMenuButton._menu?.box,
            Main.panel.statusArea.quickSettings?.menu.box]
            .filter(a => a instanceof St.Widget)
            .forEach(a => this._verre.suivre(a, 'box-shadow: none;'));

        // L'invite recrée la fiche de l'utilisateur à chaque connexion
        const suivreFiche = () => this._suivreAvatar(invite._userWell.child?._avatar);
        invite._userWell.connectObject('notify::child', suivreFiche, this);
        this._annuler.push(() => invite._userWell.disconnectObject(this));
        suivreFiche();

        if (d._logoBin.visible) {
            d._logoBin.hide();
            this._annuler.push(() => d._logoBin.show());
        }

        // Déplacer un parent déplace ses enfants sans changer leur propre allocation
        for (const a of [d, invite, invite._inputWell, invite._mainBox, d._userSelectionBox,
            d._bottomButtonGroup, d._bannerView]) {
            a.connectObject('notify::allocation', () => {
                this._verre.actualiser();
                this._eviterHorloge();
            }, this);
        }
        invite.connectObject('notify::visible', () => this._eviterHorloge(), this);
        this._annuler.push(() => [d, invite, invite._inputWell, invite._mainBox, d._userSelectionBox,
            d._bottomButtonGroup, d._bannerView].forEach(a => a.disconnectObject(this)));

        Main.layoutManager.connectObject('monitors-changed', () => this.actualiser(), this);
        this._annuler.push(() => Main.layoutManager.disconnectObject(this));
        this.actualiser();
    }

    /** Sans photo, l'avatar est une icône, recréée par le Shell à chaque changement de style. */
    _suivreAvatar(avatar) {
        if (!avatar)
            return;
        const suivre = () => {
            if (avatar.child)
                this._verre.suivre(avatar.child);
        };
        avatar.connectObject('notify::child', suivre, this._verre);
        this._annuler.push(() => avatar?.disconnectObject(this._verre));
        avatar.connectObject('destroy', () => (avatar = null), this._verre);
        suivre();
    }

    _classe(acteur, nom) {
        acteur.add_style_class_name(nom);
        this._annuler.push(() => acteur.remove_style_class_name(nom));
    }

    /** À rappeler quand le moniteur, l'échelle ou le thème change. */
    actualiser() {
        const moniteur = Main.layoutManager.primaryMonitor;
        if (!moniteur)
            return;

        const theme = this._d.get_theme_node();
        const [, teinte] = theme.lookup_color('-rouge-encre-verre', false);
        const [aRayon, rayon] = theme.lookup_length('-rouge-encre-flou', false);
        this._verre.preparer(moniteur, teinte, aRayon ? rayon : 24);
        this._verre.actualiser();

        const zones = [
            [this._horloge, 0.35, 0.07, 0.65, 0.27],
            [this._d, 0.40, 0.72, 0.60, 0.95],
            [Main.panel, 0.88, 0.0, 1.0, 0.03],
        ];
        for (const [acteur, ...zone] of zones) {
            if (this._verre.estClair(...zone))
                acteur.add_style_class_name('rouge-encre-sur-clair');
            else
                acteur.remove_style_class_name('rouge-encre-sur-clair');
        }

        const haut = Math.round(moniteur.height * HAUT_HORLOGE /
            St.ThemeContext.get_for_stage(global.stage).scaleFactor);
        this._horloge.style = `padding-top: ${haut}px;`;
    }

    // ---------------------------------------------------------------- horloge

    _creerHorloge() {
        const d = this._d;
        this._couche = new St.Widget({
            layout_manager: new Clutter.BinLayout(),
            constraints: new Layout.MonitorConstraint({primary: true}),
        });
        this._horloge = new St.BoxLayout({
            style_class: 'rouge-encre-horloge',
            orientation: Clutter.Orientation.VERTICAL,
            x_expand: true,
            y_expand: true,
            x_align: Clutter.ActorAlign.CENTER,
            y_align: Clutter.ActorAlign.START,
        });
        this._date = new St.Label({
            style_class: 'rouge-encre-horloge-date',
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._heure = new St.Label({
            style_class: 'rouge-encre-horloge-heure',
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._horloge.add_child(this._date);
        this._horloge.add_child(this._heure);
        this._couche.add_child(this._horloge);

        d.get_parent().add_child(this._couche);
        const liens = ['opacity', 'visible'].map(p =>
            d.bind_property(p, this._couche, p, 2 /* SYNC_CREATE */));

        this._temps = new GnomeDesktop.WallClock({time_only: true});
        this._temps.connectObject('notify::clock', () => this._majHorloge(), this);
        this._majHorloge();

        this._annuler.push(() => {
            this._temps.disconnectObject(this);
            this._temps.run_dispose();
            liens.forEach(l => l.unbind());
            this._couche.destroy();
        });
    }

    _majHorloge() {
        this._heure.text = this._temps.clock.trim();
        const format = Shell.util_translate_time_string('%A %B %-d');
        const date = GLib.DateTime.new_now_local().format(format);
        this._date.text = date.charAt(0).toLocaleUpperCase() + date.slice(1);
    }

    /** Efface l'horloge si l'invite monte jusqu'à elle (petit écran, connexion web, longue liste). */
    _eviterHorloge() {
        const invite = this._d._authPrompt;
        const bas = this._horloge.allocation.y2;
        const visible = !invite.visible || invite.allocation.y1 >= bas;
        if (visible === this._horlogeVisible)
            return;
        this._horlogeVisible = visible;
        this._horloge.ease({
            opacity: visible ? 255 : 0,
            duration: DUREE,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
        });
    }

    // -------------------------------------------------------------- placement

    _placer() {
        const d = this._d;
        const invite = d._authPrompt;
        const remplacer = (nom, creer) => {
            d[nom] = creer(d[nom].bind(d));
            this._annuler.push(() => {
                delete d[nom];
                d.queue_relayout();
            });
        };
        // Place une boîte pour que le bas de l'identité (avatar et nom) tombe sur LIGNE_IDENTITE
        const ancrer = (cadre, boite, identite) => {
            const hauteur = boite.y2 - boite.y1;
            const ligne = cadre.y1 + (cadre.y2 - cadre.y1) * LIGNE_IDENTITE;
            const y = Math.min(ligne - identite, cadre.y2 - MARGE_BAS - hauteur);
            boite.y1 = Math.floor(Math.max(cadre.y1, y));
            boite.y2 = boite.y1 + hauteur;
            return boite;
        };

        remplacer('_getAuthPromptAllocation', original => cadre => {
            const boite = original(cadre);
            if (invite._webLoginDialog.visible)
                return boite;
            return ancrer(cadre, boite, invite.getYAlignmentOffset(boite.x2 - boite.x1));
        });

        remplacer('_getCenterActorAllocation', original => (cadre, acteur) => {
            const boite = original(cadre, acteur);
            if (acteur !== d._userSelectionBox)
                return boite;
            const [, liste] = d._userList.get_preferred_height(-1);
            return ancrer(cadre, boite, liste);
        });

        // Le message d'accueil commence sous l'horloge
        remplacer('_getBannerAllocation', original => cadre => {
            const boite = original(cadre);
            const hauteur = boite.y2 - boite.y1;
            boite.y1 = Math.max(boite.y1, this._horloge.allocation.y2);
            boite.y2 = boite.y1 + hauteur;
            return boite;
        });
        d.queue_relayout();
    }

    // ------------------------------------------------- utilisateurs côte à côte

    _adapterListe() {
        const d = this._d;
        const liste = d._userList;
        const regler = (objet, valeurs) => {
            const avant = {};
            for (const cle in valeurs)
                avant[cle] = objet[cle];
            objet.set(valeurs);
            return () => objet.set(avant);
        };

        this._annuler.push(
            regler(liste, {
                hscrollbar_policy: St.PolicyType.EXTERNAL, // défile, sans barre
                vscrollbar_policy: St.PolicyType.NEVER,
            }),
            regler(liste._box, {
                orientation: Clutter.Orientation.HORIZONTAL,
                x_align: Clutter.ActorAlign.CENTER,
            }),
            regler(d._notListedButton, {x_align: Clutter.ActorAlign.CENTER}));

        const items = new Map();
        const adapter = item => {
            if (items.has(item))
                return;
            const fiche = item._userWidget;
            const remettre = [
                regler(item, {x_expand: false}),
                regler(fiche, {
                    orientation: Clutter.Orientation.VERTICAL,
                    x_align: Clutter.ActorAlign.CENTER,
                }),
            ];
            fiche.remove_style_class_name('horizontal');
            fiche.add_style_class_name('vertical');
            remettre.push(() => {
                fiche.remove_style_class_name('vertical');
                fiche.add_style_class_name('horizontal');
            });
            items.set(item, remettre);
            this._suivreAvatar(fiche._avatar);
            item.connectObject(
                'destroy', () => items.delete(item),
                'key-focus-in', () => this._montrer(liste, item), this);
        };
        liste._items.forEach(adapter);
        liste.connectObject('item-added', (_l, item) => adapter(item), this);
        liste.hadjustment.connectObject('notify::value', () => this._verre.actualiser(), this);
        this._annuler.push(() => {
            liste.disconnectObject(this);
            liste.hadjustment.disconnectObject(this);
            for (const [item, remettre] of items) {
                item.disconnectObject(this);
                remettre.forEach(f => f());
            }
        });
    }

    /** Le Shell ne fait défiler la liste que verticalement. */
    _montrer(liste, item) {
        const {x1, x2} = item.allocation;
        const defilement = liste.hadjustment;
        if (x1 >= defilement.value && x2 <= defilement.value + defilement.page_size)
            return;
        defilement.ease((x1 + x2 - defilement.page_size) / 2, {
            duration: DUREE,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
        });
    }

    detruire() {
        if (!this._d)
            return;
        this._d = null;
        this._verre.detruire();
        for (const f of this._annuler.reverse()) {
            try {
                f();
            } catch (e) {
                logError(e, 'Rouge Encre : remise en place incomplète');
            }
        }
        this._annuler = [];
    }
}

export default class RougeEncreGdm extends Extension {
    enable() {
        this._injections = new InjectionManager();
        const appliquer = dialogue => this._appliquer(dialogue);
        // Le dialogue peut exister déjà, ou être créé après l'activation
        this._injections.overrideMethod(ScreenShield.prototype, '_ensureUnlockDialog', original =>
            function (...args) {
                const ok = original.apply(this, args);
                if (this._dialog)
                    appliquer(this._dialog);
                return ok;
            });
        St.ThemeContext.get_for_stage(global.stage).connectObject('changed', () => {
            this._attente ||= GLib.idle_add_once(GLib.PRIORITY_DEFAULT, () => {
                this._attente = 0;
                this._synchroniser();
            });
        }, this);
        if (Main.screenShield?._dialog)
            appliquer(Main.screenShield._dialog);
    }

    _appliquer(dialogue) {
        if (this._dialogue === dialogue)
            return;
        this._ecran?.detruire();
        this._ecran = null;
        this._dialogue = dialogue;
        dialogue.connectObject('destroy', () => {
            this._ecran?.detruire();
            this._ecran = null;
            this._dialogue = null;
        }, this);
        this._synchroniser();
    }

    /** N'agit qu'avec le CSS de Rouge Encre : en contraste élevé, GNOME charge un autre thème. */
    _synchroniser() {
        if (!this._dialogue)
            return;
        try {
            const [notreCss] = this._dialogue.get_theme_node().lookup_color('-rouge-encre-verre', false);
            if (notreCss && this._ecran) {
                this._ecran.actualiser();
            } else if (notreCss) {
                this._ecran = new EcranMacos(this._dialogue);
            } else {
                this._ecran?.detruire();
                this._ecran = null;
            }
        } catch (e) {
            logError(e, 'Rouge Encre : disposition macOS abandonnée, thème CSS seul');
        }
    }

    disable() {
        if (this._attente)
            GLib.source_remove(this._attente);
        this._attente = 0;
        St.ThemeContext.get_for_stage(global.stage).disconnectObject(this);
        this._injections?.clear();
        this._injections = null;
        this._dialogue?.disconnectObject(this);
        this._ecran?.detruire();
        this._ecran = null;
        this._dialogue = null;
    }
}
