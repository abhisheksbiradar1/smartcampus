import os
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

AI_DIR = os.path.dirname(os.path.abspath(__file__))
CATEGORY_MODEL_PATH = os.path.join(AI_DIR, "category_model.pkl")
PRIORITY_MODEL_PATH = os.path.join(AI_DIR, "priority_model.pkl")

_cat_model = None
_pri_model = None


def _load_models():
    global _cat_model, _pri_model
    if _cat_model is None and os.path.exists(CATEGORY_MODEL_PATH):
        _cat_model = joblib.load(CATEGORY_MODEL_PATH)
    if _pri_model is None and os.path.exists(PRIORITY_MODEL_PATH):
        _pri_model = joblib.load(PRIORITY_MODEL_PATH)
    return _cat_model, _pri_model


def predict_complaint(title, description):
    """Return (category, priority, confidence_0_to_1) or (None, None, None)."""
    text = f"{title or ''} {description or ''}".strip()
    if not text:
        return None, None, None

    cat_model, pri_model = _load_models()
    if not cat_model or not pri_model:
        return None, None, None

    cat_pred = cat_model.predict([text])[0]
    cat_probs = cat_model.predict_proba([text])[0]
    confidence = round(float(max(cat_probs)), 4)

    pri_pred = pri_model.predict([text])[0]
    return cat_pred, pri_pred, confidence


def find_similar_complaints(title, description, existing_complaints, threshold=0.35):
    """Find potential duplicate complaints using TF-IDF cosine similarity."""
    new_text = f"{title or ''} {description or ''}".strip()
    if not new_text or not existing_complaints:
        return []

    corpus = [new_text] + [f"{c.title} {c.description}" for c in existing_complaints]
    try:
        vec = TfidfVectorizer(stop_words="english")
        matrix = vec.fit_transform(corpus)
    except ValueError:
        return []

    sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
    matches = []
    for comp, score in zip(existing_complaints, sims):
        if score >= threshold:
            matches.append((comp, round(float(score), 2)))

    matches.sort(key=lambda item: item[1], reverse=True)
    return matches[:3]