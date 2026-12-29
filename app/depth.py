"""Estimates how far away things are in each picture, for the 3D camera effect. python depth.py model.onnx in1 out1 in2 out2 ..."""
import os, sys
import numpy as np
from PIL import Image, ImageFilter
def main(a):
    import onnxruntime as ort
    o = ort.SessionOptions(); o.intra_op_num_threads = max(1, min(6, (os.cpu_count() or 2) - 1))
    s = ort.InferenceSession(a[0], o, providers=["CPUExecutionProvider"]); inp = s.get_inputs()[0].name
    for src, out in zip(a[1::2], a[2::2]):
        im = Image.open(src).convert("RGB")
        x = np.asarray(im.resize((518, 518), Image.BICUBIC), np.float32) / 255
        x = ((x - [.485, .456, .406]) / [.229, .224, .225]).astype(np.float32).transpose(2, 0, 1)[None]
        d = np.squeeze(s.run(None, {inp: x})[0]); lo, hi = np.percentile(d, 2), np.percentile(d, 98)
        d = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
        g = Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(5))
        w, h = im.size; g.resize((w // 2, h // 2), Image.BICUBIC).save(out); print("done", flush=True)
if __name__ == "__main__":
    main(sys.argv[1:])
