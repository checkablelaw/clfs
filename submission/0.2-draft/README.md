# Submission 0.2 draft

One private report about one reference, with what each edition of the law shows. It isn't tied to one register. This is a proposal: no client or server takes it, and 0.1 stays as it is, for made-up law only.

## Check one submission

Run this from the root of the repository:

```sh
check/run submission/0.2-draft/finding-submission.example.json
check/run submission/0.2-draft/finding-submission.example.json submission/0.2-draft/files
```

The first command checks the form and prints `valid`. The second also reads the publisher's files in the folder and prints `replayed`. It finds each file by its hash, so names don't matter. It reads words and links from XML files in UTF-8 only.

| Answer | Exit | Meaning |
|---|---|---|
| `valid` | 0 | The form is right. Nothing was compared with a file |
| `replayed` | 0 | The files, spans, words and raw links are as the submission says |
| `invalid_json`, `unsupported_contract`, `invalid_submission`, `too_large` | 1 | Refused. `invalid_submission` names each place, never the value |
| `evidence_mismatch` | 1 | A file is there and shows something else |
| `evidence_missing` | 2 | No file in the folder has the hash of an edition or its manifest |
| `link_unconfirmed` | 2 | The rest is as the submission says, but it gives no link and a tag at that place may be one |

## Observed and assumed

`editions` holds observations only. `proposed_target` holds what the reporter thinks the reference should point at, and why. A proposal inside an edition is refused.

| Observed | Field in `editions` |
|---|---|
| The edition | `rendition`, the register's own label |
| The day asked for | `as_of` |
| The register as seen on | `as_known_on`, the day of retrieval as the reporter states it |
| The file | `fingerprint`, `retrieved_at`, optional `publisher_url` |
| The register's list of editions | `manifest`, optional |
| The article or paragraph | `unit` and `span` |
| The reference in it | `reference_span` and `words` |
| Its link, if the register made one | `link.raw` as the file has it, `link.target` as the register's rules read it |

`reported` is the reference the report is about. `controls` are references in the same file that the reporter reads as right. That they're right is the reporter's reading. Their values are observations.

Field names and spans follow [VLRS](https://github.com/checkablelaw/vlrs) 0.1.0-beta.2. A span counts bytes from 0, and its end is one past the last byte. Its hash covers those bytes, tags included. A hash of the visible text doesn't fit here: it stays the same when a link changes.

**Two editions show two days.** They don't show that the fault was there in between, or when it first appeared online. The format has no field for a duration. A register can rewrite an old edition, so `as_known_on` is the day of retrieval and no other.

## Rules outside the schema

1. Every date exists, and `as_known_on` is the UTC day on which both the file and its manifest were retrieved.
2. No edition is given twice.
3. A span ends after it starts, and `reference_span` lies inside `span`.
4. If there's a proposed target, at least one edition has another link or none.
5. `lines.end` isn't before `lines.start`, and `evidence` names nothing twice, as in 0.1.
6. The request is at most 65,536 bytes, as in 0.1.

## What a pass leaves open

`replayed` means that the bytes are as the submission says. It isn't a judgement on the law. A reviewer still has to check:

- the days: `retrieved_at` and `as_known_on` are the reporter's statement, and no file proves them;
- the edition: `rendition` isn't compared with the file or the manifest, nor is `as_of`, so one file under two labels passes. Any real date passes as `as_of`, also a day such as 1001-01-01 that a register may write where it has none. Rule 7 of VLRS section 10.5 refuses such a day in the rows of a run and in a resolution. A submission is neither, so the rule doesn't apply here;
- the unit: a span may hold another article or paragraph than the one named;
- the link: `link.raw` may come from any attribute in the reference, and `link.target` isn't derived from it, because the check doesn't know each register's rules;
- a link left out: the check doesn't know which tags are links. Without a link it answers `replayed` only when no tag with attributes lies in the reference or anywhere around it. Otherwise it answers `link_unconfirmed` and names those tags, for plain words too. It doesn't see a link that the file keeps in another place;
- the proposed target, which is a legal reading.

## Missing before a real report

- An intake that takes 0.2. In 0.1 the server looks the citation up in a Source release. 0.2 names no release, so someone has to fetch the files and replay them.
- The files themselves. A submission carries hashes. If the publisher replaces a file, the evidence is lost unless the reporter kept a copy, and there's no agreed way to hand one over.
- Access to a private origin. `origin` can name a private GitHub repository. Which owners are accepted, how a reviewer gets in and how long the link is kept are open.
- Terms for the reporter: the rights in what they write, and how personal data in free text is handled.
- Review by someone other than the reporter, before any ID is assigned.

## Left out on purpose

- The text of the linked article. A reviewer opens it from `link.target`.
- The place of a unit in the law, such as its chapter. `link.raw` keeps it where the register gives it. A register that repeats article numbers within one law needs more.
- The register's own dates of force and change. They're in the manifest and the file, and they would read as a duration.
- VLRS results and caveats, such as `dangling`. Those are for the reviewer.
- An older view of the register than the day of retrieval.
- The tool the reporter used. The bytes can be checked without it.
- Origins outside GitHub, attachments, and faults that aren't about a reference.

## Files

[The schema](finding-submission.schema.json), [an example with two editions](finding-submission.example.json), [an example where a later edition links elsewhere](finding-submission.corrected.example.json), [an example without a link](finding-submission.plain.example.json), [the cases](cases.json) and [the made-up law](files) they rest on.
