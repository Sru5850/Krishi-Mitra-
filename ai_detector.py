"""Local inference wrapper for Abuzaid01/plant-disease-classifier.

Uses the repository's published EfficientNet-B2 + attention architecture and
its model.pth checkpoint. Predictions are educational estimates, not diagnoses.
"""
import os
from functools import lru_cache

import torch
import torch.nn as nn
import torch.nn.functional as F
from huggingface_hub import hf_hub_download
from PIL import Image, UnidentifiedImageError
from torchvision import models, transforms

MODEL_ID = os.environ.get("PLANT_DISEASE_MODEL", "Abuzaid01/plant-disease-classifier")
MODEL_FILENAME = os.environ.get("PLANT_DISEASE_MODEL_FILE", "model.pth")


class PlantDiseaseClassifier(nn.Module):
    def __init__(self, num_classes: int, dropout_rate: float = 0.3):
        super().__init__()
        self.backbone = models.efficientnet_b2(weights=None)
        num_features = self.backbone.classifier[1].in_features
        self.backbone.classifier = nn.Identity()
        self.attention = nn.Sequential(
            nn.AdaptiveAvgPool2d(1), nn.Flatten(),
            nn.Linear(num_features, num_features // 4), nn.ReLU(),
            nn.Linear(num_features // 4, num_features), nn.Sigmoid(),
        )
        self.classifier = nn.Sequential(
            nn.Dropout(dropout_rate), nn.Linear(num_features, 512),
            nn.BatchNorm1d(512), nn.ReLU(),
            nn.Dropout(dropout_rate * 0.5), nn.Linear(512, 256),
            nn.BatchNorm1d(256), nn.ReLU(),
            nn.Dropout(dropout_rate * 0.3), nn.Linear(256, num_classes),
        )

    def forward(self, x):
        features = self.backbone.features(x)
        pooled = F.adaptive_avg_pool2d(features, 1).flatten(1)
        attended = pooled * self.attention(features)
        return self.classifier(attended)


@lru_cache(maxsize=1)
def _load_model():
    """Download once, then keep model in memory for subsequent requests."""
    checkpoint_path = hf_hub_download(repo_id=MODEL_ID, filename=MODEL_FILENAME)
    # This checkpoint contains tensors and basic Python containers only.
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    if not isinstance(checkpoint, dict) or not {
        "class_names", "model_state_dict"
    }.issubset(checkpoint):
        raise RuntimeError(
            f"The checkpoint '{MODEL_FILENAME}' does not contain the expected class_names "
            "and model_state_dict entries. Check the model repository and checkpoint file."
        )
    class_names = checkpoint["class_names"]
    model = PlantDiseaseClassifier(num_classes=len(class_names))
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    return model, class_names


_PREPROCESS = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def predict_leaf(image_path, top_k=3):
    """Return top-k labels and raw model scores (not calibrated confidence)."""
    try:
        with Image.open(image_path) as source:
            image = source.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("That file is not a readable image. Please upload a JPG or PNG leaf photo.") from exc

    model, class_names = _load_model()
    tensor = _PREPROCESS(image).unsqueeze(0)
    with torch.inference_mode():
        probabilities = torch.softmax(model(tensor), dim=1)[0]
        count = min(max(int(top_k), 1), len(class_names))
        scores, indices = torch.topk(probabilities, count)

    return [
        {"label": str(class_names[index]).replace("_", " "),
         "score": round(float(score) * 100, 1)}
        for score, index in zip(scores.tolist(), indices.tolist())
    ]
