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

- **Skill:** the method, with a catalogue of machine habits in English and worked examples.
- **`scan.py`:** a script that lists candidates to look at, repeated constructions included.
- **`facts.py`:** a script that compares two versions, from the figures and names to conditions such as "unless".

The scripts need Python 3.9 or later. Without Python, the skill does the same checks by hand and says so.

## Data

The scripts read the files you name and print to the terminal. They write nothing, use no network and start no other program. The plugin collects no data and connects to no service. Claude can open a source that you named and can start a second agent as a reader.

Claude edits the files you name. Before that, it puts a copy of the original in a temporary folder on your computer and leaves it there, so that the two versions can be compared and the first one recovered.

## Limits

The scanner finds surface habits only and marks some good sentences too. The fact check compares words and cannot judge meaning. The plugin does not translate and is not made to get past an AI detector. For French texts, use [unslop-fr](https://github.com/alp78/unslop/tree/main/plugins/unslop-fr).

Licence: Apache 2.0. Source, tests and credits: [github.com/alp78/unslop](https://github.com/alp78/unslop).
