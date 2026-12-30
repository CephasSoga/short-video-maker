"""Every sentence the app itself can say, in English and French. The page's own wording is in ui/text.js."""
import os
from common import data_dir, load_json, WIN
T = {
 "start": ("Getting ready", "Préparation"),
 "write": ("Writing the script", "Écriture du scénario"),
 "voice": ("Recording the voice", "Enregistrement de la voix"),
 "cast": ("Designing the characters", "Création des personnages"),
 "film": ("Filming the scenes", "Tournage des scènes"),
 "film_n": ("{done} of {n} scenes ready", "Scènes prêtes : {done} sur {n}"),
 "film_queue": ("{done} of {n} scenes ready, waiting for a free place", "Scènes prêtes : {done} sur {n}, en attente d’une place libre"),
 "pics": ("Creating the pictures", "Création des images"),
 "pics_n": ("Picture {i} of {n}", "Image {i} sur {n}"),
 "depth": ("Adding camera movement", "Ajout des mouvements de caméra"),
 "mix": ("Mixing the sound", "Mixage du son"),
 "edit": ("Editing the video", "Montage de la vidéo"),
 "done": ("Finished", "Terminé"),
 "e_empty": ("Describe your video first.", "Décrivez d’abord votre vidéo."),
 "e_own": ("In this mode the narrator says exactly what you type. Please write at least a sentence or two.", "Dans ce mode, le narrateur dit exactement ce que vous écrivez. Écrivez au moins une ou deux phrases."),
 "e_long": ("That is about {s} seconds of speech and the limit is 60. Please shorten it to about {w} words.", "Cela fait environ {s} secondes de parole et la limite est de 60. Raccourcissez le texte à environ {w} mots."),
 "e_busy": ("A video is already being made. Please wait for it to finish.", "Une vidéo est déjà en cours. Attendez qu’elle soit terminée."),
 "e_resume": ("The app was closed before your last video was finished. Choose Continue to carry on where it stopped.", "L’application a été fermée avant la fin de votre dernière vidéo. Choisissez Continuer pour reprendre là où elle s’est arrêtée."),
 "e_nothing": ("There is nothing to continue.", "Il n’y a rien à reprendre."),
 "e_connect": ("Connect your free Agnes account to film real scenes.", "Connectez votre compte Agnes gratuit pour tourner de vraies scènes."),
 "e_net": ("The internet connection dropped. Check it, then choose Continue. Everything finished so far is kept.", "La connexion internet a été coupée. Vérifiez-la, puis choisissez Continuer. Tout ce qui est terminé est conservé."),
 "e_key": ("Agnes no longer accepts your key. Open Settings, paste a new one, then choose Continue.", "Agnes n’accepte plus votre clé. Ouvrez les Réglages, collez-en une nouvelle, puis choisissez Continuer."),
 "e_credit": ("Agnes says this account has no free allowance left. Nothing was charged. Everything finished is kept.", "Agnes indique que ce compte n’a plus de crédit gratuit. Rien n’a été facturé. Tout ce qui est terminé est conservé."),
 "e_balance": ("Your Agnes balance is too low for fast filming. Add credit on the Agnes site, or carry on with free filming. Everything finished is kept.", "Votre solde Agnes est insuffisant pour le tournage rapide. Ajoutez du crédit sur le site d’Agnes, ou continuez en tournage gratuit. Tout ce qui est terminé est conservé."),
 "e_full": ("The free studio has been full for a long time. Choose Continue a little later. The scenes already filmed are kept.", "Le studio gratuit est complet depuis longtemps. Choisissez Continuer un peu plus tard. Les scènes déjà tournées sont conservées."),
 "e_script": ("The script service did not answer properly. Please choose Continue to try again.", "Le service d’écriture n’a pas répondu correctement. Choisissez Continuer pour réessayer."),
 "e_refused": ("The free service declined this idea, perhaps because of a sensitive word. Please rephrase it.", "Le service gratuit a refusé cette idée, peut-être à cause d’un mot sensible. Reformulez-la."),
 "e_script_quota": ("This internet connection has used up today’s free script writing. Connect a free Agnes account in Settings, or use your own words.", "Cette connexion internet a épuisé l’écriture gratuite du jour. Connectez un compte Agnes gratuit dans les Réglages, ou utilisez votre propre texte."),
 "e_pics": ("The free picture service is busy. Choose Continue in a few minutes. Finished pictures are kept.", "Le service d’images gratuit est surchargé. Choisissez Continuer dans quelques minutes. Les images terminées sont conservées."),
 "e_pics_day": ("Today’s free pictures are used up. They return at midnight UTC. Finished pictures are kept.", "Les images gratuites du jour sont épuisées. Elles reviennent à minuit UTC. Les images terminées sont conservées."),
 "e_disk": ("Your PC is almost out of disk space. Free up about 1 GB, then choose Continue.", "Votre PC n’a presque plus d’espace disque. Libérez environ 1 Go, puis choisissez Continuer."),
 "e_bug": ("Something went wrong. Choose Continue to try again. If it keeps happening, copy the details and send them to the person who gave you the app.", "Un problème est survenu. Choisissez Continuer pour réessayer. Si cela se répète, copiez les détails et envoyez-les à la personne qui vous a donné l’application."),
 "e_update": ("The app could not check for updates. Look at your internet connection and try again later.", "Impossible de rechercher les mises à jour. Vérifiez votre connexion internet et réessayez plus tard."),
 "e_gone": ("That video is no longer there.", "Cette vidéo n’existe plus."),
 "e_open": ("Please open the app from its icon.", "Ouvrez l’application depuis son icône."),
 "e_keyform": ("That does not look like a complete key. Please copy it again.", "Cette clé semble incomplète. Copiez-la de nouveau."),
 "e_keybad": ("Agnes did not accept that key. Please copy it again from your Agnes account.", "Agnes n’a pas accepté cette clé. Copiez-la de nouveau depuis votre compte Agnes."),
 "e_offline": ("The app could not reach Agnes. Check your internet connection and try again.", "L’application n’a pas pu joindre Agnes. Vérifiez votre connexion internet et réessayez."),
 "n_still1": ("One scene could not be filmed, so it is an animated picture. You can film it again.", "Une scène n’a pas pu être tournée, c’est donc une image animée. Vous pouvez la tourner de nouveau."),
 "n_still": ("{n} scenes could not be filmed, so they are animated pictures. You can film them again.", "{n} scènes n’ont pas pu être tournées, ce sont donc des images animées. Vous pouvez les tourner de nouveau."),
 "fatal": ("The app could not start.\n\n{e}\n\nPlease restart the PC and try again.", "L’application n’a pas pu démarrer.\n\n{e}\n\nRedémarrez le PC et réessayez."),
}
def settings_path(): return os.path.join(data_dir(), "settings.json")
def lang():
    l = (load_json(settings_path(), {}) or {}).get("lang")
    if l in ("en", "fr"): return l
    if WIN:
        import ctypes
        return "fr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 0x0c else "en"
    return "fr" if os.environ.get("LANG", "").startswith("fr") else "en"
def tr(key, l=None, **kw):
    if not key: return ""
    return T[key][(l or lang()) == "fr"].format(**kw)
