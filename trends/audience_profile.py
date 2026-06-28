import re
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

AUDIENCES = ["economists", "data", "international", "lawyers"]

# Seed descriptions — what each audience actually cares about reading
AUDIENCE_SEEDS = {
    "economists": [
        "AI impact on jobs, employment, wages, labour markets, and workforce displacement",
        "economic growth, productivity, trade policy, tariffs, and digital economy",
        "automation displacing workers, layoffs, hiring trends, and future of work",
        "AI in financial markets, investment, macroeconomic forecasting, and GDP",
        "WTO trade rules, export controls, digital trade, and international economic policy",
    ],
    "data": [
        "machine learning engineering, MLOps, model deployment, and data pipelines",
        "data science, SQL, analytics engineering, data warehousing, and BI tools",
        "LLMs, embeddings, RAG, fine-tuning, and AI application development",
        "deep learning, neural network architectures, and model training techniques",
        "data visualization, statistical analysis, Python, pandas, and Jupyter",
    ],
    "international": [
        "AI geopolitics, US-China tech competition, chip export controls, and strategic rivalry",
        "international AI governance, multilateral agreements, and digital trade rules",
        "AI development in the Global South, Africa, and emerging economies",
        "EU AI regulation, digital sovereignty, tech diplomacy, and cross-border data flows",
        "national AI strategies, AI race, semiconductor supply chains, and tech decoupling",
    ],
    "lawyers": [
        "AI regulation, compliance, liability, and legal frameworks",
        "EU AI Act, GDPR, data protection, and AI governance legislation",
        "AI and intellectual property, copyright, training data rights, and WIPO",
        "legal technology, AI tools for law firms, contract analysis, and e-discovery",
        "AI ethics, accountability, algorithmic bias, and fairness in legal contexts",
    ],
}

_model = None
_profiler = None


def _get_model():
    global _model
    if _model is None:
        print("[Profiler] Loading sentence-transformer model...")
        _model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
    return _model


def _clean(text):
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _article_text(article):
    return _clean(f"{article['title']} {(article.get('summary') or '')[:400]}")


class AudienceProfiler:
    def __init__(self):
        model = _get_model()
        self.model = model
        self.seed_embeddings = {}
        for audience, seeds in AUDIENCE_SEEDS.items():
            embs = model.encode(seeds, normalize_embeddings=True, show_progress_bar=False)
            self.seed_embeddings[audience] = embs.mean(axis=0, keepdims=True)

    def semantic_similarity(self, article, audience):
        if audience not in self.seed_embeddings:
            return 0.0
        text = _article_text(article)
        emb = self.model.encode([text], normalize_embeddings=True, show_progress_bar=False)
        return float(cosine_similarity(emb, self.seed_embeddings[audience])[0][0])


def get_profiler(all_articles=None):
    global _profiler
    if _profiler is None:
        _profiler = AudienceProfiler()
    return _profiler


def reset_profiler():
    global _profiler
    _profiler = None
