"""FastAPI server: POST /predict with an image -> top-3 diseases + bilingual treatment."""
import io, json, pathlib, torch, torch.nn as nn
from fastapi import FastAPI, File, UploadFile, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, UnidentifiedImageError
from torchvision import models, transforms as T
from . import auth

BASE = pathlib.Path(__file__).parent
CONF_THRESHOLD = 0.60  # below this we tell the farmer the result is uncertain
NOT_LEAF = "Not_a_leaf"  # extra class added by make_negatives.py
NOT_LEAF_THRESHOLD = 0.50  # reject the photo if the model gives this much to Not_a_leaf
app = FastAPI(title="Crop Disease Detector")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
auth.init_db()
app.include_router(auth.router)

TREAT = json.loads((BASE / "treatments.json").read_text(encoding="utf-8"))
tf = T.Compose([T.Resize((224, 224)), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
model, classes = None, []

def load():
    global model, classes
    if not (BASE / "model.pt").exists():
        return
    classes = json.loads((BASE / "classes.json").read_text())
    ck = torch.load(BASE / "model.pt", map_location="cpu")
    if ck["arch"] == "mobilenet_v2":
        m = models.mobilenet_v2(); m.classifier[1] = nn.Linear(m.last_channel, len(classes))
    else:
        m = models.efficientnet_b0(); m.classifier[1] = nn.Linear(m.classifier[1].in_features, len(classes))
    m.load_state_dict(ck["state_dict"]); m.eval(); model = m

load()

def parse(name):
    plant, _, disease = name.partition("___")
    return plant.replace("_", " ").replace(",", ""), disease.replace("_", " ").strip()

def log_scan(request, top, uncertain):
    """If the farmer is signed in, record the scan as a notification (stored as data, translated by the page)."""
    user = auth.current_user(request)
    if not user:
        return
    pct = round(top["confidence"] * 100)
    if uncertain:
        note = {"k": "nUnsure"}
    elif top["healthy"]:
        note = {"k": "nHealthy", "plant": top["plant"], "pct": pct}
    else:
        note = {"k": "nScan", "plant": top["plant"], "disease": top["disease"], "pct": pct}
    auth.add_notification(user["id"], json.dumps(note, ensure_ascii=False))

@app.post("/predict")
async def predict(request: Request, file: UploadFile = File(...)):
    if model is None:
        raise HTTPException(503, "Model not trained yet. Run train.py first.")
    try:
        img = Image.open(io.BytesIO(await file.read())).convert("RGB")
    except UnidentifiedImageError:
        raise HTTPException(400, "Please upload a valid image (JPG or PNG).")
    with torch.no_grad():
        probs = torch.softmax(model(tf(img).unsqueeze(0)), 1)[0]
    if NOT_LEAF in classes:
        nl = classes.index(NOT_LEAF)
        if probs[nl].item() >= NOT_LEAF_THRESHOLD:
            return {"not_leaf": True, "uncertain": False, "results": []}
        probs = probs.clone(); probs[nl] = 0  # never show Not_a_leaf as a disease option
    top = probs.topk(3)
    results = []
    for p, i in zip(top.values.tolist(), top.indices.tolist()):
        name = classes[i]
        plant, disease = parse(name)
        healthy = disease.lower() == "healthy"
        t = TREAT["_healthy"] if healthy else TREAT.get(name, TREAT["_generic"])
        results.append({"class": name, "plant": plant, "disease": disease, "healthy": healthy,
                        "confidence": round(p, 4), "treatment": t})
    out = {"uncertain": results[0]["confidence"] < CONF_THRESHOLD, "results": results}
    log_scan(request, results[0], out["uncertain"])
    return out

@app.get("/health")
def health():
    return {"model_loaded": model is not None, "classes": len(classes)}

# Must stay LAST: serves frontend/index.html, styles.css and script.js at "/"
app.mount("/", StaticFiles(directory=str(BASE.parent / "frontend"), html=True), name="frontend")
