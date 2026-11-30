"""Build the 'Not_a_leaf' class so the model can reject non-leaf photos.

Downloads three public image sets (pets, flowers, textures), samples images from them,
and saves them as 256x256 JPEGs into data/plantvillage/Not_a_leaf.
Add your own photos too (people, rooms, desk, hands, soil, sky, vehicles), and use --extra
to pull from any other folder of images.

Usage:
  python make_negatives.py
  python make_negatives.py --per_source 1000 --extra "C:\\path\\to\\scene_images"
Afterwards you can delete data/_downloads to free disk space.
"""
import argparse, pathlib, random
from PIL import Image
from torchvision import datasets

EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

def save(img, path):
    img.convert("RGB").resize((256, 256)).save(path, quality=90)

def from_dataset(name, ds, n, out):
    idx = random.sample(range(len(ds)), min(n, len(ds)))
    for k, i in enumerate(idx):
        save(ds[i][0], out / f"{name}_{k:05d}.jpg")
    print(f"{name}: saved {len(idx)}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/plantvillage/Not_a_leaf")
    ap.add_argument("--tmp", default="data/_downloads")
    ap.add_argument("--per_source", type=int, default=1000)
    ap.add_argument("--extra", nargs="*", default=[], help="extra folders of images to sample from")
    a = ap.parse_args()
    random.seed(42)
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)

    from_dataset("pets", datasets.OxfordIIITPet(a.tmp, split="trainval", download=True), a.per_source, out)
    from_dataset("flowers", datasets.Flowers102(a.tmp, split="test", download=True), a.per_source, out)
    from_dataset("textures", datasets.DTD(a.tmp, split="train", download=True), a.per_source, out)

    for folder in a.extra:
        files = [p for p in pathlib.Path(folder).rglob("*") if p.suffix.lower() in EXT]
        pick = random.sample(files, min(a.per_source, len(files)))
        for k, p in enumerate(pick):
            try:
                save(Image.open(p), out / f"extra_{pathlib.Path(folder).name}_{k:05d}.jpg")
            except Exception as e:
                print("skip", p, e)
        print(f"{folder}: saved {len(pick)}")

    print("Total images in Not_a_leaf:", len(list(out.glob('*.jpg'))))

if __name__ == "__main__":
    main()
