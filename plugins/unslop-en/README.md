# Unslop English

Edits an English text that is already written so that its reader can use it. The plugin removes filler, clichés and claims with no source. It keeps every price, date and condition, then compares the facts of the two versions.

It is made for texts with consequences, such as an offer or a letter to an authority. It also works on all the pages of a site.

## Install

```
/plugin install unslop-en --marketplace alp78/unslop
```

## Use

- `/unslop-en offer.md` edits one file.
- `/unslop-en docs/` says how many texts a folder holds, then edits them.
- "Check status.md for slop, change nothing" gives a report only.
- "This page sounds like AI, clean it up. The facts are in facts.md" works without the command.

You get a short report: the main changes, what was removed, and the facts that need your answer. Nothing is committed, published or sent unless you ask.

## Contents

One skill, which is text only: the method, a catalogue of machine habits in English, and worked examples.

## Privacy

The plugin contains instructions for Claude and no program. It collects no data and connects to no service. Claude can open a source that you named and can start a second agent as a reader.

Claude edits the files you name. Before that, it puts a copy of the original in a temporary folder on your computer and leaves it there, so that the two versions can be compared and the first one recovered.

[Privacy policy](https://github.com/alp78/unslop/blob/main/PRIVACY.md)

## Limits

Claude makes the comparison itself, so it can miss a detail. Reread the figures and the conditions of a text that commits you. The plugin does not translate and is not made to get past an AI detector. For French texts, use [unslop-fr](https://github.com/alp78/unslop/tree/main/plugins/unslop-fr).

Licence: Apache 2.0. Source, tests and credits: [github.com/alp78/unslop](https://github.com/alp78/unslop).
