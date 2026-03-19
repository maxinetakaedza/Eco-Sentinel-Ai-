from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from PIL import Image
from torchvision import transforms

from ecosentinel.model import build_model, ModelConfig
from ecosentinel.impact import estimate_impact
from ecosentinel.behavior import recommend_actions


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--image", type=str, required=True)
    p.add_argument("--artifacts", type=str, default="artifacts")
    p.add_argument("--backbone", type=str, default="mobilenet_v2", choices=["mobilenet_v2", "resnet18"])
    p.add_argument("--assume_correct", action="store_true", help="Assume predicted class is correct for impact estimate")
    args = p.parse_args()

    artifacts = Path(args.artifacts)
    classes_path = artifacts / "classes.json"
    model_path = artifacts / "model.pt"

    if not classes_path.exists():
        raise SystemExit(f"Missing {classes_path}. Train first to create it.")
    if not model_path.exists():
        raise SystemExit(f"Missing {model_path}. Train first to create it.")

    class_names = json.loads(classes_path.read_text(encoding="utf-8"))

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    model = build_model(ModelConfig(num_classes=len(class_names), backbone=args.backbone))
    model.load_state_dict(torch.load(model_path, map_location=device))
    model.to(device)
    model.eval()

    tfm = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
    ])

    img = Image.open(args.image).convert("RGB")
    x = tfm(img).unsqueeze(0).to(device)

    with torch.inference_mode():
        logits = model(x)
        probs = torch.softmax(logits, dim=1)[0]
        idx = int(torch.argmax(probs).item())
        label = class_names[idx]
        conf = float(probs[idx].item())

    print(f"predicted_class={label} confidence={conf:.4f}")

    if args.assume_correct:
        impact = estimate_impact(label)
        recs = recommend_actions(label)
        print("impact_estimate:", json.dumps(impact, indent=2))
        print("recommendations:", json.dumps(recs, indent=2))


if __name__ == "__main__":
    main()