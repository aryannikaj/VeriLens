"""Package the validation-selected portrait model without pickle."""
import hashlib
import json
from safetensors.torch import load_file, save_file
import torch
from prepare_spectrum import root, out, cache, np

scores=json.loads((out/"blend.json").read_text())
weight=float(max(scores,key=scores.get))
state={"weight":torch.tensor(weight)}
if weight:
    state.update(load_file(str(cache/"portrait_cnn.safetensors")))
if weight < 1:
    with np.load(cache/"spectrum.npz",allow_pickle=False) as f:
        state.update({"freq."+k:torch.from_numpy(v) for k,v in f.items()})
target=cache/"portrait256.safetensors"
save_file(state,str(target))
print("CNN weight",weight,"SHA256",hashlib.sha256(target.read_bytes()).hexdigest())
