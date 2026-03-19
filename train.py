from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

from ecosentinel.model import build_model, ModelConfig


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data_dir", type=str, required=True, help="Path containing train/ and val/ folders")
    p.add_argument("--epochs", type=int, default=5)
    p.add_argument("--batch_size", type=int, default=32)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--backbone", type=str, default="mobilenet_v2", choices=["mobilenet_v2", "resnet18"])
    p.add_argument("--out_dir", type=str, default="artifacts")
    args = p.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    train_dir = Path(args.data_dir) / "train"
    val_dir = Path(args.data_dir) / "val"

    tfm_train = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(15),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
    ])
    tfm_val = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
    ])

    ds_train = datasets.ImageFolder(train_dir.as_posix(), transform=tfm_train)
    ds_val = datasets.ImageFolder(val_dir.as_posix(), transform=tfm_val)

    class_names = ds_train.classes
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(out_dir / "classes.json", "w", encoding="utf-8") as f:
        json.dump(class_names, f, indent=2)

    dl_train = DataLoader(ds_train, batch_size=args.batch_size, shuffle=True, num_workers=2)
    dl_val = DataLoader(ds_val, batch_size=args.batch_size, shuffle=False, num_workers=2)

    model = build_model(ModelConfig(num_classes=len(class_names), backbone=args.backbone))
    model.to(device)

    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    loss_fn = nn.CrossEntropyLoss()

    best_val_acc = 0.0
    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        for xb, yb in dl_train:
            xb, yb = xb.to(device), yb.to(device)
            opt.zero_grad()
            logits = model(xb)
            loss = loss_fn(logits, yb)
            loss.backward()
            opt.step()
            total_loss += float(loss.item()) * xb.size(0)

        model.eval()
        correct = 0
        n = 0
        with torch.inference_mode():
            for xb, yb in dl_val:
                xb, yb = xb.to(device), yb.to(device)
                pred = model(xb).argmax(dim=1)
                correct += int((pred == yb).sum().item())
                n += xb.size(0)

        train_loss = total_loss / max(1, len(ds_train))
        val_acc = correct / max(1, n)
        print(f"epoch={epoch} train_loss={train_loss:.4f} val_acc={val_acc:.4f}")

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), out_dir / "model.pt")
            print(f"saved: {out_dir / 'model.pt'} (val_acc={best_val_acc:.4f})")


if __name__ == "__main__":
    main()