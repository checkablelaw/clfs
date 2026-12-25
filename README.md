<img src=".github/assets/header.webp" width="840" alt="Checkable Law: CLFS">

# CLFS

CLFS is a proposed exchange format for reports about faults in published law.

**Draft for comment.** Open an [issue](https://github.com/checkablelaw/clfs/issues) to comment on the format. Don't put a real report in one: issues are public, and no intake for reports is open. Nothing here assigns a CLF ID.

A CLF is one Checkable Law Finding with its own ID. A submission is the private report that comes before it.

## Formats

| Format | What it holds | State |
|---|---|---|
| `checkablelaw.finding-submission/0.1-draft` | One private report on made-up law | [Here](submission/0.1-draft), unchanged from [Checkable CLI at `763477e`](https://github.com/checkablelaw/cli/tree/763477e5dd082aacb5ab5195e5689d09b6954bbe). `check` takes it |
| `checkablelaw.finding-submission/0.2-draft` | One private report on real or made-up law, with the evidence per edition | [Here](submission/0.2-draft/README.md), a proposal. `check` refuses it |
| `checkablelaw-finding/0.2-draft` | One cleared, public revision of a finding, with its ID | Not in this repository |

The last two are separate formats with the same version number. A submission never turns into a public record by itself: it has no field for an ID, a status, a review or a clearance.

## Check it

You need Python 3.10 or later, Rust 1.88 or later, and `check` from Checkable CLI at `763477e`:

```sh
cargo install --locked --git https://github.com/checkablelaw/cli --rev 763477e5dd082aacb5ab5195e5689d09b6954bbe checkable-cli
check/run
```

If `check` isn't on your path, set `CHECK` to where it is. The first run downloads one Python package, `jsonschema`, into `check/.venv`. After that it works offline.

`check/run` runs every case in the two `cases.json` files. It also:

- compares the 0.1 schema and example with their SHA-256 at `763477e`;
- has `check finding validate` answer the 0.1 cases, and refuse the 0.2 examples;
- has `check law` hash the 0.2 evidence again, with each linked reference rewritten as a VLRS reference.

It exits 0 when everything passes, 1 when a case fails and 2 when it couldn't run.

## Licence

| Part | Licence |
|---|---|
| The text apart from the commands below, the 0.2 schema, the 0.2 examples and made-up law, and both `cases.json` files | [CC BY 4.0](LICENSE.txt) |
| The checker, `check/check.py` and `check/run` | [Apache License 2.0](check/LICENSE-2.0.txt) |
| The commands in the code blocks of this README and of `submission/0.2-draft/README.md` | [Apache License 2.0](check/LICENSE-2.0.txt) |
| The schema and the example of 0.1, copied from Checkable CLI | [Apache License 2.0](check/LICENSE-2.0.txt) |

[NOTICE](NOTICE) holds the copyright lines for the Apache parts. The 0.2 schema takes its definitions `reference`, `number` and `commit` and its field `proposed_fix` from the 0.1 schema. The same rights holders license them here under CC BY 4.0 as well.

[A separate notice](.github/assets/NOTICE.md) covers the banner and the names in it. None of these licences covers a publisher's files, other third-party material or a private report that someone writes in this format.
