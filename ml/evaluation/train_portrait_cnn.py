from prepare_spectrum import base, cache, out, np, Image, ThreadPoolExecutor
from app.detectors.image.portrait_spectrum import network, thumbnail, probabilities
from sklearn.model_selection import train_test_split
from safetensors.torch import save_file, load_file
import json, torch
from torch.nn.functional import binary_cross_entropy_with_logits as loss_fn

torch.set_num_threads(4)
torch.manual_seed(73)


def read(path):
    with Image.open(base/path) as im:
        return thumbnail(im.convert("RGB"))


def pixels(files):
    with ThreadPoolExecutor(6) as pool:
        array=np.stack(list(pool.map(read,files)))
    return torch.from_numpy(array).permute(0,3,1,2).float()/127.5-1


def infer(model,x):
    model.eval()
    with torch.inference_mode():
        return torch.cat([model(b).flatten() for b in x.split(128)]).sigmoid().numpy()


def train():
    data=np.load(cache/"spectrumTrain.npz")
    y=data["y"]
    train,val=train_test_split(np.arange(len(y)),test_size=.15,random_state=42,stratify=y)
    with np.load(cache/"spectrum.npz") as f:
        freq=probabilities(data["x"][val],dict(f))
    x=pixels(data["files"])
    print(x.shape,flush=True)
    target=torch.from_numpy(y).float()
    model=network().to(memory_format=torch.channels_last)
    opt=torch.optim.AdamW(model.parameters(),lr=.002)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,12)
    best=-1
    for epoch in range(12):
        model.train()
        for i in torch.as_tensor(train)[torch.randperm(len(train))].split(128):
            batch=x[i]
            if torch.rand(())<.5: batch=batch.flip(-1)
            opt.zero_grad()
            loss=loss_fn(model(batch).flatten(),target[i])
            loss.backward()
            opt.step()
        schedule.step()
        score=infer(model,x[val])
        acc=float(((score>=.5)==y[val]).mean())
        print(epoch,acc,flush=True)
        if acc>best:
            best=acc
            save_file({k:v.contiguous() for k,v in model.state_dict().items()},str(cache/"portrait_cnn.safetensors"))
            preds=score
    results={w:float((((1-w)*freq+w*preds>=.5)==y[val]).mean()) for w in [0,.25,.5,.75,1]}
    print(results,flush=True)
    (out/"blend.json").write_text(json.dumps(results,indent=2))


if __name__=="__main__":
    train()

