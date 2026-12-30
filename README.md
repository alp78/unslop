# Unslop

Two Claude plugins that edit texts you have already written, one for French and one for English. They remove what wastes the reader's time and check that no price, date or condition changed on the way.

| Plugin | Language | Start it with |
|---|---|---|
| [unslop-fr](plugins/unslop-fr) | French | `/unslop-fr page.md` |
| [unslop-en](plugins/unslop-en) | English | `/unslop-en page.md` |

They are made for texts with consequences, such as an offer or a letter to an authority. They also work on all the pages of a site.

## Example

Before:

> In today's fast-paced world, backups are more crucial than ever. Our robust solution runs every night, ensuring complete peace of mind for your business. Recovery time is not guaranteed for servers we do not host, unless agreed in writing.

After, with a facts sheet that confirms the nightly backup and the copy in Geneva:

> The service copies your servers every night and keeps the copy in a data centre in Geneva. Recovery time is not guaranteed for servers we do not host, unless agreed in writing.

The promise with no source is gone and the copy in Geneva is mentioned. The reservation has not moved.

## Install

In Claude Code:

```
/plugin marketplace add alp78/unslop
/plugin install unslop-fr@unslop
/plugin install unslop-en@unslop
```

Each plugin works on its own. Then type the command with a file or a folder, or ask in your own words: "this page sounds like AI, clean it up".

## Method

1. **Settle the rules.** What the text commits its author to comes first, then your request, then your project's writing rules, then the skill.
2. **Read the substance.** Each paragraph has to survive four questions, such as "could a competitor print this sentence unchanged?" and "how do we know?".
3. **Put the text in order.** An explanation opens on its subject, a report on the decision it needs.
4. **Rewrite the sentences** from their meaning, with a catalogue of habits and worked examples in the language of the text.
5. **Check the result.** Claude compares the two versions in both directions, from the figures and dates to conditions such as "unless". For a longer text, a second agent reads the new version without knowing what changed.
6. **Report** the main changes and the facts that need your answer. Nothing is committed, published or sent unless you ask.

When a detail is missing, the plugins leave a visible gap and ask you. They are told never to invent a figure, a client or a quotation. A sound text is left alone.

## Optional scripts

The plugins contain text only, because the plugin directory accepts scripts only from verified organisations. Two Python scripts that do part of the work mechanically are in [tools](tools), for use on their own. They need Python 3.9 or later and nothing else.

- `python3 tools/scan.py page.md` lists candidates: stock phrases, vague verbs, and the constructions that a text or a whole folder uses again and again.
- `python3 tools/facts.py old.md new.md` compares two versions and prints what was added, what was lost, and the sentences whose "not", "unless" or "must" has disappeared.

Both read the files you name and print to the terminal. They write nothing, use no network and start no other program. They exit with code 2 when they could not read a file, so that a check that did not run never looks like a clean one.

## Privacy

The plugins contain instructions for Claude and no program. They collect no data and connect to no service. Claude itself handles your text under the terms of your Claude plan. The skill can also ask Claude to open a source you named, or to start a second agent as a reader.

Claude edits the files you name. Before that, it puts a copy of the original in a temporary folder on your computer and leaves it there, so that the two versions can be compared and the first one recovered.

[Privacy policy](PRIVACY.md)

## Limits

- Stock phrases are only the surface. In 224 French texts written by language models with no style instruction, the scanner in `tools` found nothing certain in 114. A clean scan proves nothing, which is why the reading comes first.
- Claude makes the comparison itself, so it can miss a detail. Reread the figures and the conditions of a text that commits you, or run `facts.py`.
- The plugins are not made to get past an AI detector.

## Tests

```bash
python3 tests/selftest.py
python3 tests/check_repo.py
tests/run_evals.sh fr --help
```

The first two check the scripts and the contents of the plugins. The third runs the [test cases](evals) through Claude Code and uses your own account.

The French figure above comes from the [public corpus of slopcheck-fr](https://github.com/tns-research/slopcheck-fr). As a control, the scanner finds 6 certain hits in the 64,863 words of Darwin's book on worms, and none in a chapter by the naturalist Jean-Henri Fabre.

## Credits and licence

[Apache 2.0](LICENSE). The projects and texts this work draws on are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Other projects use the name "unslop", in particular [unslop by theclaymethod](https://github.com/theclaymethod/unslop) for prose. This one is separate from them.
