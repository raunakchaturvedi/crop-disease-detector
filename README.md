# KisanSeva – Crop Disease Detection

A web app where a farmer uploads a photo of a leaf and gets the likely disease with treatment advice. A transfer-learned CNN (EfficientNet-B0) does the classification, a FastAPI backend serves it, and the page works in six languages.

> **Guidance only.** Results are not a diagnosis. Confirm with a local Krishi Vigyan Kendra (KVK) or agriculture officer before spraying any chemical.

## Features

- Classifies leaves into 38 PlantVillage classes (14 crops, 26 diseases plus healthy), with top-3 predictions and a confidence bar
- Rejects photos that are not leaves (extra `Not_a_leaf` class) and warns when the model is unsure
- Warns when the selected crop does not match the photo
- Page translated into English, Hindi, Punjabi, Bengali, Marathi and Tamil. Treatment advice is currently available in English and Hindi only
- Registration and sign-in (passwords hashed, session cookie), with a notification for every scan
- Training script with evaluation reports (classification report, confusion matrix, accuracy curve)

## Project structure

```
backend/
  app.py              FastAPI server: /predict, /health, serves the frontend
  auth.py             accounts, sessions, notifications (SQLite)
  treatments.json     treatment advice in English and Hindi
  model.pt            trained model            (created by train.py)
  classes.json        class names              (created by train.py)
frontend/
  index.html  styles.css  script.js  i18n.js   the web page and its translations
train.py              transfer-learning training and evaluation
make_negatives.py     builds the Not_a_leaf class
reports/              metrics from the last training run
```

## Setup

Requires Python 3.10+.

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
```

`pip install` gives you the CPU build of PyTorch. For an NVIDIA GPU, install the matching build from [pytorch.org](https://pytorch.org/get-started/locally/) first, for example:

```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

## Run the app

```bash
uvicorn backend.app:app --port 8000
```

Open <http://127.0.0.1:8000> (do not open `index.html` directly from disk). `/health` shows whether the model is loaded and how many classes it has.

## Train the model yourself

1. Download the **PlantVillage Dataset** from Kaggle and keep only the `color` folder. Arrange it as `data/plantvillage/<Plant___Disease>/*.jpg` (38 class folders). The dataset is not included in this repository.
2. Build the non-leaf class (downloads about 1.7 GB of public images, then samples about 3,000):
   ```bash
   python make_negatives.py
   ```
   Add your own phone photos of people, rooms, soil and so on to `data/plantvillage/Not_a_leaf` for better rejection.
3. Train:
   ```bash
   python train.py --data data/plantvillage --arch efficientnet_b0 --epochs 3 --finetune_epochs 3 --bs 16
   ```
   Use `--arch mobilenet_v2` for a lighter model. Outputs go to `backend/` and `reports/`.

## Results

Validation accuracy of about **99%** on a random 80/20 split of PlantVillage (EfficientNet-B0, 6 epochs of training: head only, then fine-tuning).

**Limitations**
- PlantVillage photos are lab-style (one leaf, plain background). A random split can put near-duplicate photos in both train and validation, so 99% overstates accuracy on new leaves.
- Real field photos with soil, hands and shadows are likely to score lower. Test with your own photos before relying on it.
- Only the 14 PlantVillage crops are supported. Leaves of other crops (rice, wheat, cotton, sugarcane) will be misclassified or flagged as uncertain.
- Non-leaf rejection is only as good as the images it was trained on.
- Treatment text should be reviewed by an agriculture expert before real-world use.

## Data and credits

- Dataset: PlantVillage. Hughes and Salathé, *An open access repository of images on plant health to enable the development of mobile disease diagnostics*, arXiv:1511.08060.
- Model: EfficientNet-B0 / MobileNetV2 pretrained on ImageNet via torchvision.
- Non-leaf images: Oxford-IIIT Pets, Flowers102 and DTD (via torchvision).

## Deployment notes

When serving over HTTPS the session cookie is marked secure automatically. The login rate limit is kept in memory and resets when the server restarts. User data lives in `backend/kisanseva.db`, which is excluded from git.
