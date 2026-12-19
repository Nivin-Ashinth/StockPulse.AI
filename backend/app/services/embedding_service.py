import hashlib
import math
import re
from typing import List, Sequence


EMBEDDING_DIM = 384
TOKEN_RE = re.compile(r"[a-z0-9]+")


def compute_text_embedding(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """
    Generate a normalized 384-dim deterministic semantic feature-hashing vector.
    Compatible with PostgreSQL pgvector cosine distance (<=>) and local similarity search.
    """
    vec = [0.0] * dim
    if not text:
        return vec
    tokens = TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec

    # Include unigrams and bigrams for better phrase matching
    features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return float(dot / (na * nb))


def compute_content_hash(headline: str, summary: str = "") -> str:
    normalized = " ".join(TOKEN_RE.findall(f"{headline} {summary}".lower()))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
