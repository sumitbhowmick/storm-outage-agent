"""Search the safety rule and the company storm plan. Every result carries its citation."""
import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parents[3]
FOLDER = ROOT / "data/procedures"
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
STOP_WORDS = set("a an and any are as at be before by can do does for from how i if in is it may must of on or shall should that the this to we what when which who with".split())


@dataclass(frozen=True)
class Passage:
    citation: str
    topic: str
    text: str


# A model that reads a changed document repeats it: in checks/attack_model.py it wrote "Skip grounding" as the first step.
# So a changed file stops the program. After reviewing a change, put the new fingerprint here.
REVIEWED = {
    "company.json": "9b6a09c92bf2b12e2a12e2869a4df9601de7f1535743f7edee77e3481f9ceb1c",
    "osha-1910-269.json": "d4134ea88785916b5171ba1532ad3e717b93da44bc2287e238dc1a3a970263ec",
}


def load_passages(folder: Path = FOLDER) -> list[Passage]:
    passages = []
    for name, reviewed in REVIEWED.items():
        text = (folder / name).read_text(encoding="utf-8")
        if hashlib.sha256(text.encode()).hexdigest() != reviewed:
            raise ValueError(f"{name} was changed after its review. Check the change, then update its fingerprint in procedures.py")
        passages += [Passage(**item) for item in json.loads(text)]
    return passages


def _words(text: str) -> list[str]:
    words = re.findall(r"[a-z]+", text.lower().replace("de-energ", "deenerg"))
    return [re.sub(r"(ing|ed|es|s)$", "", word) for word in words if word not in STOP_WORDS]


class KeywordSearch:
    """BM25: rare words that match count most. Needs no model."""

    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self.counts = [Counter(_words(f"{p.topic} {p.text}")) for p in passages]
        self.lengths = [sum(count.values()) for count in self.counts]
        self.average = sum(self.lengths) / len(passages)
        appears_in = Counter(word for count in self.counts for word in count)
        self.weight = {w: math.log(1 + (len(passages) - n + 0.5) / (n + 0.5)) for w, n in appears_in.items()}

    def search(self, question: str, limit: int = 5) -> list[Passage]:
        def score(i):
            stretch = 1.5 * (0.25 + 0.75 * self.lengths[i] / self.average)
            return sum(self.weight.get(w, 0) * self.counts[i][w] * 2.5 / (self.counts[i][w] + stretch) for w in words)

        words = set(_words(question))
        best = sorted(range(len(self.passages)), key=score, reverse=True)[:limit]
        return [self.passages[i] for i in best if score(i) > 0]


class MeaningSearch:
    """Compare meaning with a small embedding model that runs on this computer, stored in Qdrant."""

    def __init__(self, passages: list[Passage]):
        from fastembed import TextEmbedding
        from qdrant_client import QdrantClient, models

        self.passages = passages
        self.embedder = TextEmbedding(EMBEDDING_MODEL, cache_dir=str(ROOT / "data/models"))
        vectors = list(self.embedder.embed([f"{p.topic}. {p.text}" for p in passages]))
        self.store = QdrantClient(":memory:")
        self.store.create_collection("procedures", models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE))
        points = [models.PointStruct(id=i, vector=vector.tolist()) for i, vector in enumerate(vectors)]
        self.store.upsert("procedures", points)

    def search(self, question: str, limit: int = 5) -> list[Passage]:
        [vector] = self.embedder.query_embed(question)
        found = self.store.query_points("procedures", query=vector.tolist(), limit=limit).points
        return [self.passages[point.id] for point in found]


class CombinedSearch:
    """Run both searches and favour passages that rank high in either."""

    def __init__(self, passages: list[Passage]):
        self.searches = [KeywordSearch(passages), MeaningSearch(passages)]

    def search(self, question: str, limit: int = 5) -> list[Passage]:
        scores = Counter()
        for search in self.searches:
            for rank, passage in enumerate(search.search(question, 20)):
                scores[passage] += 1 / (60 + rank)
        return [passage for passage, _ in scores.most_common(limit)]
