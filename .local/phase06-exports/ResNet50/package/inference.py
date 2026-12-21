from pathlib import Path
import json
import numpy as np
from PIL import Image
import onnxruntime as ort

ROOT = Path(__file__).resolve().parent
meta = json.loads((ROOT / 'preprocessing.json').read_text())
class_map = json.loads((ROOT / 'class_mapping.json').read_text())
labels = [name for name, _ in sorted(class_map.items(), key=lambda item: item[1])]
size = meta['input_size']
mean, std = np.asarray(meta['normalization_mean'], dtype=np.float32), np.asarray(meta['normalization_std'], dtype=np.float32)

def predict(image_path: str):
    image = Image.open(image_path).convert('RGB').resize((size[1], size[0]))
    tensor = ((np.asarray(image, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None]
    session = ort.InferenceSession(str(ROOT / 'model.onnx'), providers=['CPUExecutionProvider'])
    logits = session.run(None, {session.get_inputs()[0].name: tensor})[0][0]
    probabilities = np.exp(logits - logits.max()); probabilities /= probabilities.sum()
    return labels[int(probabilities.argmax())], {label: float(probabilities[i]) for i, label in enumerate(labels)}
