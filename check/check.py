"""Checks a 0.2 draft submission, and every case of both drafts. See README.md."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import xml.parsers.expat
from datetime import date

import jsonschema

ROOT = pathlib.Path(__file__).resolve().parent.parent
DRAFTS = ROOT / "submission"
CONTRACT = "checkablelaw.finding-submission/0.2-draft"
MAX_BODY = 65536
PINNED = {
    "finding-submission.schema.json": "d9b00caef2eab2bfef5cfcbf354f2696f09869c2f0b94037becca7228095fde6",
    "finding-submission.example.json": "e88be4d4143a5b47e33b43e0fbe44490ebb110bb9cbe616805a0c097c9a7da50",
}


class Refused(Exception):
    def __init__(self, error, problems=()):
        super().__init__(error)
        self.error, self.problems = error, list(problems)


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def parse(data):
    def unique(pairs):
        if len({name for name, _ in pairs}) != len(pairs):
            raise ValueError("a member name is given twice")
        return dict(pairs)

    def number(text):
        value = float(text)
        return int(value) if value.is_integer() else value

    def constant(text):
        raise ValueError(f"{text} is not JSON")

    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_float=number, parse_constant=constant)
        json.dumps(value, ensure_ascii=False).encode("utf-8")  # refuses a lone surrogate
    except ValueError as error:
        raise Refused("invalid_json") from error
    return value


def pattern(_, regex, instance, __):
    # Python's $ also matches before a last line break, which JSON Schema's doesn't.
    if isinstance(instance, str) and not re.search(re.sub(r"\$$", r"\\Z", regex), instance):
        yield jsonschema.ValidationError("does not match")


def validate(data):
    """The submission, when its form is right. Says nothing about whether the evidence is true."""
    value = parse(data)
    if isinstance(value, dict) and value.get("contract", CONTRACT) != CONTRACT:
        raise Refused("unsupported_contract")
    schema = json.loads((DRAFTS / "0.2-draft/finding-submission.schema.json").read_bytes())
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.validators.extend(jsonschema.Draft202012Validator, {"pattern": pattern})
    errors = validator(schema).iter_errors(value)
    problems = [f"/{'/'.join(map(str, e.absolute_path))}: {e.validator}" for e in errors] or beyond_the_schema(value)
    if problems:
        raise Refused("invalid_submission", problems)
    body = {"confirmed": sha(b""), "submission": value}
    if len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()) > MAX_BODY:
        raise Refused("too_large")
    return value


def beyond_the_schema(value):
    problems = []
    for at, day in days(value):
        try:
            date.fromisoformat(day)
        except ValueError:
            problems.append(f"{at}: no such day")
    seen = set()
    for i, edition in enumerate(value["editions"]):
        at = f"/editions/{i}"
        if edition["rendition"] in seen:
            problems.append(f"{at}/rendition: given twice")
        seen.add(edition["rendition"])
        retrieved = {read["retrieved_at"][:10] for read in (edition, edition.get("manifest", edition))}
        if retrieved != {edition["as_known_on"]}:
            problems.append(f"{at}/as_known_on: not the day of every retrieval")
        for name, observed in references(edition):
            unit, reference = observed["span"], observed["reference_span"]
            for member, span in (("span", unit), ("reference_span", reference)):
                if span["end"] <= span["start"]:
                    problems.append(f"{at}/{name}/{member}: end is not after start")
            if reference["start"] < unit["start"] or reference["end"] > unit["end"]:
                problems.append(f"{at}/{name}/reference_span: outside the unit")
    if "proposed_target" in value and all(
        e["reported"].get("link", {}).get("target") == value["proposed_target"]["target"] for e in value["editions"]
    ):
        problems.append("/proposed_target/target: every edition already links there")
    evidence = value.get("evidence", [])
    named = [(f"/{n}", value[n]) for n in ("origin", "proposed_fix") if n in value]
    for at, reference in named + [(f"/evidence/{i}", r) for i, r in enumerate(evidence)]:
        lines = reference.get("lines")
        if lines and lines["end"] < lines["start"]:
            problems.append(f"{at}/lines: end is before start")
    for i, later in enumerate(evidence):
        if any(same(earlier, later) for earlier in evidence[:i]):
            problems.append(f"/evidence/{i}: given twice")
    return problems


def days(value):
    for i, edition in enumerate(value["editions"]):
        yield f"/editions/{i}/as_of", edition["as_of"]
        yield f"/editions/{i}/as_known_on", edition["as_known_on"]
        yield f"/editions/{i}/retrieved_at", edition["retrieved_at"][:10]
        if "manifest" in edition:
            yield f"/editions/{i}/manifest/retrieved_at", edition["manifest"]["retrieved_at"][:10]
    for i, source in enumerate(value.get("proposed_target", {}).get("sources", [])):
        yield f"/proposed_target/sources/{i}/retrieved_at", source["retrieved_at"][:10]


def references(edition):
    yield "reported", edition["reported"]
    for i, control in enumerate(edition.get("controls", [])):
        yield f"controls/{i}", control


def same(a, b):
    def rest(r):
        return {k: v for k, v in r.items() if k not in ("repository", "repository_id")}

    number = a.get("repository_id")
    return rest(a) == rest(b) and (
        a["repository"].lower() == b["repository"].lower() or (number is not None and number == b.get("repository_id"))
    )


def replay(value, files):
    """Reads the publisher's files again: hashes, spans, visible words and raw links."""
    problems, missing = [], []
    for i, edition in enumerate(value["editions"]):
        at = f"/editions/{i}"
        if "manifest" in edition and edition["manifest"]["fingerprint"] not in files:
            missing.append(f"{at}/manifest/fingerprint: no file has it")
        document = files.get(edition["fingerprint"])
        if document is None:
            missing.append(f"{at}/fingerprint: no file has it")
            continue
        for name, observed in references(edition):
            for member in ("span", "reference_span"):
                span = observed[member]
                if span["end"] > len(document) or sha(document[span["start"] : span["end"]]) != span["fingerprint"]:
                    problems.append(f"{at}/{name}/{member}: other bytes")
            words, raw = read(document[observed["reference_span"]["start"] : observed["reference_span"]["end"]])
            if words != observed["words"]:
                problems.append(f"{at}/{name}/words: not the visible words")
            if "link" not in observed:
                if marked(document, observed):
                    problems.append(f"{at}/{name}/link: left out, but the file marks the reference")
            elif observed["link"]["raw"] not in raw:
                problems.append(f"{at}/{name}/link/raw: not in the reference")
    if problems:
        raise Refused("evidence_mismatch", problems)
    if missing:
        raise Refused("evidence_missing", missing)


def read(fragment):
    """The visible words of a piece of XML and every attribute value in it."""
    words, raw = [], []
    parser = xml.parsers.expat.ParserCreate()
    parser.CharacterDataHandler = words.append
    parser.StartElementHandler = lambda _, attributes: raw.extend(attributes.values())
    try:
        parser.Parse(b"<x>" + fragment + b"</x>", True)
    except xml.parsers.expat.ExpatError:
        return None, []
    return " ".join("".join(words).split()), raw


def marked(document, observed):
    """Whether a tag with attributes lies in the reference, or closely around it inside the unit."""
    unit, reference = observed["span"], observed["reference_span"]
    opened, found = [], []
    parser = xml.parsers.expat.ParserCreate()

    def position():
        return unit["start"] + parser.CurrentByteIndex - len(b"<x>")

    def start(_, attributes):
        opened.append((position(), bool(attributes), []))

    def words(text):
        for element in opened:
            element[2].append(text)

    def end(_):
        begin, has_attributes, held_words = opened.pop()
        inside = reference["start"] <= begin < reference["end"]
        around = len(opened) > 1 and begin < reference["start"] and position() >= reference["end"]
        same_words = " ".join("".join(held_words).split()) == observed["words"]
        found.append(has_attributes and (inside or (around and same_words)))

    parser.StartElementHandler, parser.CharacterDataHandler, parser.EndElementHandler = start, words, end
    try:
        parser.Parse(b"<x>" + document[unit["start"] : unit["end"]] + b"</x>", True)
    except xml.parsers.expat.ExpatError:
        return True
    return any(found)


def held(folder):
    return {sha(f.read_bytes()): f.read_bytes() for f in pathlib.Path(folder).iterdir() if f.is_file()}


def answer(data, files=None):
    try:
        value = validate(data)
        if files is not None:
            replay(value, files)
    except Refused as refused:
        return refused.error, refused.problems
    except RecursionError:
        return "invalid_json", []
    return ("valid" if files is None else "replayed"), []


def changed(folder, case):
    data = (folder / case.get("from", "finding-submission.example.json")).read_text("utf-8")
    if "replace" in case:
        before, after = case["replace"]
        assert data.count(before) >= 1, case["name"]
        return data.replace(before, after * case.get("times", 1), 1).encode()
    value = json.loads(data)
    for change in case.get("change", []):
        *path, last = change["at"].split("/")[1:]
        place = value
        for step in path:
            place = place[int(step) if isinstance(place, list) else step]
        if isinstance(place, list):
            last = int(last)
        if "copy" in change:
            place.extend(json.loads(json.dumps([place[change["copy"]]] * change.get("times", 1))))
        elif "repeat" in change:
            place[last] = change["repeat"][0] * change["repeat"][1]
        elif "to" in change:
            assert change["to"] != (place[last] if isinstance(place, list) else place.get(last)), case["name"]
            place[last] = change["to"]
        else:
            del place[last]
    return json.dumps(value, ensure_ascii=False).encode()


def with_cli(cli, data, *arguments):
    with tempfile.TemporaryDirectory() as folder:
        file = pathlib.Path(folder) / "input.json"
        file.write_bytes(data)
        run = subprocess.run([cli, *arguments, str(file)], capture_output=True, text=True, check=False)
    return run


def cli_answer(cli, data):
    run = with_cli(cli, data, "finding", "validate", "--json")
    said = json.loads(run.stdout)
    assert run.returncode == (0 if said["outcome"] == "valid" else 1), run.returncode
    return said.get("error", said["outcome"]), said.get("problems", []), said.get("fingerprint")


def as_vlrs(value, edition, observed):
    """The same observation as a VLRS reference, which check law can read."""
    source = {k: value[k] for k in ("register", "jurisdiction", "regulation")}
    source |= {k: edition[k] for k in ("rendition", "fingerprint", "as_of", "as_known_on", "publisher_url") if k in edition}
    source |= {"unit": observed["unit"], "span": observed["span"], "basis": "mechanical"}
    link = observed["link"]
    return {
        "source": source,
        "reference_span": observed["reference_span"],
        "target": link["target"] | {"identifier": link["raw"]},
        "asserted": "register",
    }


def run_cases(cli):
    failed = 0

    def report(name, wanted, got):
        nonlocal failed
        right = wanted == got
        failed += not right
        print(f"{'ok  ' if right else 'FAIL'} {name}" + ("" if right else f": wanted {wanted}, got {got}"))

    def compare(name, case, error, problems):
        at = case.get("at")
        places = sorted({p.split(": ")[0] for p in problems})
        report(name, (case["expect"], [at] if at else []), (error, places))

    old, new = DRAFTS / "0.1-draft", DRAFTS / "0.2-draft"
    for name, wanted in PINNED.items():
        report(f"0.1 {name} is the file of checkablelaw/cli at 763477e", wanted, hashlib.sha256((old / name).read_bytes()).hexdigest())
    for case in json.loads((old / "cases.json").read_bytes()):
        error, problems, print_ = cli_answer(cli, changed(old, case))
        compare(f"0.1 {case['name']}", case, error, problems)
        if "fingerprint" in case:
            report(f"0.1 {case['name']}: fingerprint", case["fingerprint"], print_)

    files = held(new / "files")
    for case in json.loads((new / "cases.json").read_bytes()):
        data = changed(new, case)
        error, problems = answer(data, files if case.get("replay") else None)
        compare(f"0.2 {case['name']}", case, error, problems)
    for example in sorted(new.glob("*.example.json")):
        data = example.read_bytes()
        report(f"0.2 {example.name} is refused by check", "unsupported_contract", cli_answer(cli, data)[0])
        value = json.loads(data)
        with tempfile.TemporaryDirectory() as cache:
            for print_, content in files.items():
                (pathlib.Path(cache) / f"blob-{print_[7:]}").write_bytes(content)
            for i, edition in enumerate(value["editions"]):
                for name, observed in references(edition):
                    if "link" not in observed:
                        continue
                    reference = as_vlrs(value, edition, observed)
                    run = with_cli(cli, json.dumps(reference).encode(), "law", "--cache", cache)
                    report(f"0.2 {example.name} edition {i} {name}: check law re-hashes it as a VLRS reference", 0, run.returncode)
                    reference["source"]["span"]["end"] += 1
                    run = with_cli(cli, json.dumps(reference).encode(), "law", "--cache", cache)
                    report(f"0.2 {example.name} edition {i} {name}: check law refuses it one byte longer", 1, run.returncode)
    print(f"{failed} failed" if failed else "all passed")
    return 1 if failed else 0


def main(arguments):
    if not arguments:
        return run_cases(os.environ.get("CHECK", "check"))
    files = held(arguments[1]) if len(arguments) > 1 else None
    outcome, problems = answer(pathlib.Path(arguments[0]).read_bytes(), files)
    print("\n".join([outcome, *problems]))
    return {"valid": 0, "replayed": 0, "evidence_missing": 2}.get(outcome, 1)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as error:
        print(f"could not run: {error if isinstance(error, OSError) else type(error).__name__}", file=sys.stderr)
        sys.exit(2)
