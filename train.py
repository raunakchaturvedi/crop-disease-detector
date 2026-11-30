"""Train a crop disease classifier with transfer learning (PlantVillage).

Usage:
  python train.py --data data/PlantVillage --arch efficientnet_b0 --epochs 8
Dataset layout: data/PlantVillage/<ClassName>/*.jpg  (e.g. Tomato___Late_blight)
Outputs: backend/model.pt, backend/classes.json, reports/ (metrics + confusion matrix)
"""
import argparse, json, os, torch, torch.nn as nn
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, models, transforms as T
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]

def build(arch, n):
    if arch == "mobilenet_v2":
        m = models.mobilenet_v2(weights="IMAGENET1K_V1")
        m.classifier[1] = nn.Linear(m.last_channel, n)
        head = m.classifier
    else:
        m = models.efficientnet_b0(weights="IMAGENET1K_V1")
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, n)
        head = m.classifier
    return m, head

def run_epoch(model, loader, loss_fn, dev, opt=None):
    model.train(opt is not None)
    tot, correct, loss_sum = 0, 0, 0.0
    with torch.set_grad_enabled(opt is not None):
        for x, y in loader:
            x, y = x.to(dev), y.to(dev)
            out = model(x); loss = loss_fn(out, y)
            if opt:
                opt.zero_grad(); loss.backward(); opt.step()
            loss_sum += loss.item() * len(y); tot += len(y)
            correct += (out.argmax(1) == y).sum().item()
    return loss_sum / tot, correct / tot

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--arch", default="efficientnet_b0", choices=["efficientnet_b0", "mobilenet_v2"])
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--finetune_epochs", type=int, default=4)
    ap.add_argument("--bs", type=int, default=32)
    a = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print("Device:", dev)

    train_tf = T.Compose([T.Resize((224, 224)), T.RandomHorizontalFlip(), T.RandomRotation(20),
                          T.ColorJitter(0.3, 0.3, 0.2), T.ToTensor(), T.Normalize(MEAN, STD)])
    val_tf = T.Compose([T.Resize((224, 224)), T.ToTensor(), T.Normalize(MEAN, STD)])
    full_tr, full_va = datasets.ImageFolder(a.data, train_tf), datasets.ImageFolder(a.data, val_tf)
    g = torch.Generator().manual_seed(42)
    idx = torch.randperm(len(full_tr), generator=g).tolist()
    cut = int(0.8 * len(idx))
    tr = DataLoader(Subset(full_tr, idx[:cut]), a.bs, shuffle=True, num_workers=2)
    va = DataLoader(Subset(full_va, idx[cut:]), a.bs, num_workers=2)
    classes = full_tr.classes
    print(len(classes), "classes,", len(idx), "images")

    model, head = build(a.arch, len(classes)); model.to(dev)
    loss_fn = nn.CrossEntropyLoss()
    history = []

    # Phase 1: train only the new head. Phase 2: fine-tune whole network at a low LR.
    for phase, (epochs, lr, freeze) in enumerate([(a.epochs, 1e-3, True), (a.finetune_epochs, 1e-4, False)], 1):
        for p in model.parameters(): p.requires_grad = not freeze
        for p in head.parameters(): p.requires_grad = True
        opt = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
        for e in range(epochs):
            tl, ta = run_epoch(model, tr, loss_fn, dev, opt)
            vl, vacc = run_epoch(model, va, loss_fn, dev)
            history.append(dict(phase=phase, epoch=e + 1, train_loss=tl, train_acc=ta, val_loss=vl, val_acc=vacc))
            print(f"phase {phase} ep {e+1}: train {ta:.3f} | val {vacc:.3f} (loss {vl:.3f})")

    # Evaluation report
    model.eval(); yt, yp = [], []
    with torch.no_grad():
        for x, y in va:
            yp += model(x.to(dev)).argmax(1).cpu().tolist(); yt += y.tolist()
    os.makedirs("reports", exist_ok=True)
    open("reports/classification_report.txt", "w").write(classification_report(yt, yp, target_names=classes, digits=4))
    json.dump(history, open("reports/history.json", "w"), indent=1)
    cm = confusion_matrix(yt, yp)
    plt.figure(figsize=(12, 12)); plt.imshow(cm, cmap="Greens"); plt.title("Confusion matrix")
    plt.xlabel("Predicted"); plt.ylabel("True"); plt.savefig("reports/confusion_matrix.png", dpi=120, bbox_inches="tight")
    plt.figure(); plt.plot([h["train_acc"] for h in history], label="train"); plt.plot([h["val_acc"] for h in history], label="val")
    plt.legend(); plt.xlabel("epoch"); plt.ylabel("accuracy"); plt.savefig("reports/accuracy_curve.png", dpi=120)

    torch.save({"arch": a.arch, "state_dict": model.state_dict()}, "backend/model.pt")
    json.dump(classes, open("backend/classes.json", "w"))
    print("Saved backend/model.pt. Reports in reports/")

if __name__ == "__main__":
    main()
