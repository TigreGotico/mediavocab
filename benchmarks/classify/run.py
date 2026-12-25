"""Compare classify_video with ovos-media-classifier on names.jsonl.

python benchmarks/classify/run.py

The ovos-media-classifier columns need that package; without it only
classify_video is scored. It is not a dependency of mediavocab.
"""
import json
from pathlib import Path

from mediavocab.taxonomy import ContentForm, MediaType
from mediavocab.text import classify_video
from mediavocab.version import __version__

try:
    from ovos_media_classifier import KeywordMediaClassifier
    from ovos_media_classifier.version import __version__ as omc_version
except ImportError:
    KeywordMediaClassifier = None

HERE = Path(__file__).parent
UNKNOWN = "unknown"
CLASSES = ("movie", "episodic_series", "music", "radio", "podcast", "tv", "audiobook", "game")
FORMS = ("trailer", "clip")
LANGS = {"en": "en-us", "pt": "pt-pt", "es": "es-es", "fr": "fr-fr", "de": "de-de"}
# The source of a name does not separate these.
SAME = {MediaType.SHORT_FILM: "movie", MediaType.MUSIC_VIDEO: "music"}
FORM_NAMES = {ContentForm.TRAILER: "trailer", ContentForm.TEASER: "trailer",
              ContentForm.EXCERPT: "clip", ContentForm.SOCIAL_CLIP: "clip"}
# metadatarr keeps the answer of classify_video only from this confidence.
STATED = 0.65


def label(media_type) -> str:
    if media_type in (None, MediaType.GENERIC):
        return UNKNOWN
    return SAME.get(media_type, media_type.value)


def mediavocab_answers(name: str, lang: str, floor: float = 0.0) -> tuple:
    result = classify_video(name, lang=lang)
    media_type = result.media_type if result.confidence >= floor else None
    return label(media_type), FORM_NAMES.get(result.content_form, result.content_form.value)


def classifiers() -> dict:
    found = {
        "classify_video": mediavocab_answers,
        "classify_video, confidence >= 0.65": lambda n, lang: mediavocab_answers(n, lang, STATED),
    }
    if KeywordMediaClassifier:
        keyword = KeywordMediaClassifier()

        def ovos(name: str, lang: str) -> tuple:
            form = keyword.classify_content_form(name, lang)
            return (label(keyword.classify_full(name, lang).media_type),
                    FORM_NAMES.get(form, form.value if form else "primary"))

        found["ovos-media-classifier"] = ovos
    return found


def share(part: int, whole: int):
    return round(part / whole, 3) if whole else None


def expected(row: dict) -> str:
    """A name that does not say its medium has no right guess."""
    return row["medium"] if row["medium_said"] else UNKNOWN


def media_scores(rows: list) -> dict:
    rows = [r for r in rows if r["medium"]]
    said = [r for r in rows if r["medium_said"]]
    unsaid = [r for r in rows if not r["medium_said"]]
    answered = [r for r in rows if r["got"] != UNKNOWN]
    right = sum(r["got"] == r["medium"] for r in said)
    return {
        "rows": len(rows),
        "said": len(said),
        "right": share(sum(r["got"] == expected(r) for r in rows), len(rows)),
        "precision": share(right, len(answered)),
        "recall": share(right, len(said)),
        "unknown": share(len(rows) - len(answered), len(rows)),
        "unknown_when_unsaid": share(sum(r["got"] == UNKNOWN for r in unsaid), len(unsaid)),
    }


def class_scores(rows: list, name: str) -> dict:
    own = [r for r in rows if r["medium"] == name]
    said = [r for r in own if r["medium_said"]]
    predicted = [r for r in rows if r["medium"] and r["got"] == name]
    right = sum(r["got"] == name for r in said)
    return {
        "rows": len(own),
        "said": len(said),
        "precision": share(right, len(predicted)),
        "recall": share(right, len(said)),
        "unknown": share(sum(r["got"] == UNKNOWN for r in own), len(own)),
        "guessed_true_medium": share(sum(r["got"] == name for r in own if not r["medium_said"]),
                                     len(own) - len(said)),
    }


def form_scores(rows: list, form: str) -> dict:
    own = [r for r in rows if r["form"] == form and r["form_said"]]
    predicted = [r for r in rows if r["got_form"] == form]
    right = sum(r["form"] == form for r in predicted)
    return {
        "rows": sum(r["form"] == form for r in rows),
        "said": len(own),
        "precision": share(right, len(predicted)),
        "recall": share(sum(r["got_form"] == form for r in own), len(own)),
    }


def kind(row: dict) -> tuple:
    """What a mistake is an example of: the right answer and the answer given."""
    return expected(row) if row["medium"] else row["form"], row["got"], row["got_form"]


def mistakes(rows: list) -> list:
    """Ten wrong answers: one of each kind, the commonest kinds first."""
    wrong = [r for r in rows if (r["medium"] and r["got"] != expected(r))
             or (r["got_form"] != r["form"] and (r["form_said"] or r["got_form"] != "primary"))]
    kinds = {}
    for row in sorted(wrong, key=lambda r: r["got"] == UNKNOWN):
        kinds.setdefault(kind(row), []).append(row)
    groups = sorted(kinds.values(), key=len, reverse=True)
    picked = [g[0] for g in groups] + [r for g in groups for r in g[1:]]
    return [{"name": r["name"], "expected": [expected(r) if r["medium"] else "any", r["form"]],
             "got": [r["got"], r["got_form"]], "like_this": len(kinds[kind(r)])}
            for r in picked[:10]]


def run() -> dict:
    with (HERE / "names.jsonl").open(encoding="utf-8") as lines:
        names = [json.loads(line) for line in lines]
    report = {"mediavocab": __version__, "names": len(names), "classifiers": {}}
    if KeywordMediaClassifier:
        report["ovos-media-classifier"] = omc_version
    for title, classify in classifiers().items():
        rows = []
        for row in names:
            got, got_form = classify(row["name"], LANGS[row["lang"]])
            rows.append({**row, "got": got, "got_form": got_form})
        report["classifiers"][title] = {
            "medium": media_scores(rows),
            "by_class": {c: class_scores(rows, c) for c in CLASSES},
            "by_language": {lang: media_scores([r for r in rows if r["lang"] == lang]) for lang in LANGS},
            "form": {f: form_scores(rows, f) for f in FORMS},
            "mistakes": mistakes(rows),
        }
    return report


def main() -> None:
    report = run()
    text = json.dumps(report, ensure_ascii=False, indent=1)
    (HERE / "results.json").write_text(text + "\n", encoding="utf-8")
    for title, scores in report["classifiers"].items():
        print(f"\n== {title}\nmedium {scores['medium']}")
        for group in ("by_class", "by_language", "form"):
            for key, value in scores[group].items():
                print(f"  {key:16} {value}")
        for miss in scores["mistakes"]:
            print(f"  {miss['like_this']:3} {miss['expected']} -> {miss['got']}  {miss['name']}")


if __name__ == "__main__":
    main()
