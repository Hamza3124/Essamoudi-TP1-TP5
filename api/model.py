"""Raccord entre l'API et le modèle entraîné au TP2.

L'API n'entraîne rien et ne connaît pas scikit-learn : elle appelle la fonction
predict() de sentiment_app.predict, qui charge models/sentiment.joblib une seule fois.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from sentiment_app.predict import chemin_modele
from sentiment_app.predict import charger_modele
from sentiment_app.predict import predict as _predict

logger = logging.getLogger("uvicorn.error")

_DEFAUT = Path(__file__).resolve().parents[1] / "models" / "sentiment.joblib"
MODEL_PATH = Path(os.getenv("MODEL_PATH", str(_DEFAUT)))

SEUIL_ABSTENTION = 0.60


class SentimentClassifier:
    """Enveloppe du modèle TP2 avec l'interface attendue par l'API."""

    model_name = "tfidf-logreg (TP2, models/sentiment.joblib)"

    def __init__(self) -> None:
        chemin = chemin_modele()
        charger_modele()  # lève FileNotFoundError si absent
        logger.info("Modèle chargé depuis %s", chemin)

    def predict(self, text: str) -> dict:
        """Renvoie {'label': 'POSITIVE'|'NEGATIVE'|'INDETERMINE', 'score': float, 'text': aperçu}."""
        r = _predict(text)  # lève ValueError si texte vide
        score = float(r["score"])
        if score < SEUIL_ABSTENTION:
            label = "INDETERMINE"
        else:
            label = r["label"].upper()
        return {"label": label, "score": score, "text": text[:100]}


def load_model() -> SentimentClassifier:
    """Construit le classifier (le cache de chargement est dans sentiment_app.predict)."""
    return SentimentClassifier()


