"""Word error rate of each cached transcript against eval/gold/<name>.txt. Usage: python eval/wer.py"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import config  # noqa: E402


def words(t):
    return re.findall(r"[a-z0-9]+", t.lower())


def wer(ref, hyp):
    d = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        prev, d[0] = d[0], i
        for j, h in enumerate(hyp, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r != h))
    return d[-1] / max(len(ref), 1)


for cp in glob.glob(os.path.join(config.CACHE_DIR, "ingest", "*.json")):
    doc = json.load(open(cp, encoding="utf-8"))
    gold = os.path.join(os.path.dirname(__file__), "gold", os.path.splitext(doc["name"])[0] + ".txt")
    if doc["kind"] == "audio" and os.path.exists(gold):
        print(f"{doc['name']}: WER {wer(words(open(gold, encoding='utf-8').read()), words(doc['text'])):.1%} "
              f"({doc['read_method']})")
