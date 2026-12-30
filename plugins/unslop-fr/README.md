# Unslop French

*Edits finished French texts and checks that no price, date or condition changed. English summary at the end.*

L’extension Unslop French corrige un texte français déjà rédigé pour que son lecteur puisse s’en servir. Elle retire le remplissage et les affirmations sans source. Les prix et les conditions ne changent pas. Claude compare ensuite les faits des deux versions.

Elle est prévue pour les textes qui engagent leur auteur, par exemple une offre ou une lettre à une administration. Elle corrige aussi toutes les pages d’un site.

## Installation

```
/plugin install unslop-fr --marketplace alp78/unslop
```

## Utilisation

- `/unslop-fr offre.md` corrige un fichier.
- `/unslop-fr docs/` annonce le nombre de textes d’un dossier, puis les corrige.
- « Contrôle statut.md sans rien changer » donne uniquement un compte rendu.
- « Cette page sonne IA, corrige-la. Les faits sont dans faits.md » fonctionne sans la commande.

Un court compte rendu présente les principaux changements et les passages supprimés. Il signale aussi les faits qui attendent votre réponse. Aucun texte n’est publié ou envoyé sans votre demande.

## Contenu

Un seul skill, composé uniquement de textes. Il réunit la méthode et un catalogue des tics d’écriture machine en français, complétés par des exemples corrigés.

## Confidentialité

L’extension contient des consignes pour Claude et aucun programme. Elle ne collecte aucune donnée et ne se connecte à aucun service. Claude peut ouvrir une source que vous avez citée et demander une relecture à un second agent.

Claude modifie les fichiers que vous indiquez. Une copie de l’original est d’abord placée dans un dossier temporaire de votre ordinateur, où elle reste. Elle sert à comparer les deux versions et à retrouver la première.

[Politique de confidentialité](https://github.com/alp78/unslop/blob/main/PRIVACY.md#politique-de-confidentialité)

## Limites

Claude fait la comparaison lui-même et peut manquer un détail. Relisez les chiffres et les conditions d’un texte qui vous engage. L’extension ne traduit pas et n’est pas conçue pour tromper un détecteur d’IA. Pour un texte anglais, utilisez [unslop-en](https://github.com/alp78/unslop/tree/main/plugins/unslop-en).

## English summary

Type `/unslop-fr` with a file or a folder, or ask in your own words. The plugin holds one skill, which is text only. It collects no data and connects to no service. Claude can open a source that you named and can start a second agent as a reader. Before an edit, it leaves a copy of the original in a temporary folder on your computer. [Privacy policy](https://github.com/alp78/unslop/blob/main/PRIVACY.md)

## Licence

Apache 2.0. Le code source et les crédits se trouvent sur [github.com/alp78/unslop](https://github.com/alp78/unslop).
