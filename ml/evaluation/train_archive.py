"""Train the existing three frequency classifiers on grouped archive data."""
from prepare_archive import cache, root, csv, np, hashlib
from app.detectors.image.portrait_spectrum import probabilities
import json
import torch
from torch import nn
from safetensors.torch import save_file, load_file
from sklearn.metrics import confusion_matrix, roc_auc_score, precision_score, recall_score, f1_score

out = root/"ml/evaluation/archive256"


def metrics(y, scores):
    pred = scores >= .5
    tn, fp, fn, tp = confusion_matrix(y, pred).ravel()
    decided = (scores <= .25) | (scores >= .90)
    return dict(n=len(y), tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp),
                accuracy=float((pred == y).mean()), precision=float(precision_score(y, pred)),
                recall=float(recall_score(y, pred)), f1=float(f1_score(y, pred)),
                auc=float(roc_auc_score(y, scores)), fpr=float(fp/(fp+tn)),
                fnr=float(fn/(fn+tp)), coverage=float(decided.mean()),
                inconclusive=int((~decided).sum()), errors_decided=int(((pred != y)&decided).sum()),
                real_flagged=int(((scores >= .90)&(y == 0)).sum()),
                synthetic_missed=int(((scores <= .25)&(y == 1)).sum()))


def fit(x, y, train, val, k, drop):
    torch.manual_seed(73+k)
    model = nn.Sequential(nn.Linear(x.size(1),128), nn.ReLU(), nn.Dropout(drop),
                          nn.Linear(128,32), nn.ReLU(), nn.Dropout(.2), nn.Linear(32,1))
    opt = torch.optim.AdamW(model.parameters(),lr=.001)
    loss_fn = nn.BCEWithLogitsLoss()
    best = float("inf")
    xv, yv = x[val], y[val]
    for epoch in range(20):
        model.train()
        for idx in train[torch.randperm(len(train))].split(512):
            opt.zero_grad()
            loss = loss_fn(model(x[idx]).flatten(), y[idx])
            loss.backward()
            opt.step()
        model.eval()
        with torch.inference_mode():
            loss = loss_fn(model(xv).flatten(), yv).item()
        print(k, epoch+1, round(loss,6), flush=True)
        if loss < best:
            best, step = loss, epoch
            state = {}
            for j, layer in enumerate((model[0],model[3],model[6])):
                state[f"freq.w{k}{j}"] = layer.weight.detach().clone()
                state[f"freq.b{k}{j}"] = layer.bias.detach().clone()
        if epoch-step >= 4:
            break
    return state, dict(epoch=step+1, validation_loss=best)


def train():
    torch.set_num_threads(4)
    out.mkdir(exist_ok=True)
    with (cache/"index.csv").open() as f:
        rows = list(csv.DictReader(f))
    raw = np.load(cache/"x.npy", mmap_mode="r")[:len(rows)]
    y = np.array([int(r["synthetic"]) for r in rows])
    splits = np.array([r["split"] for r in rows])
    idx = {s: torch.from_numpy(np.flatnonzero(splits == s)) for s in ("train","val","test")}
    counts = {s:np.bincount(y[i.numpy()]).tolist() for s,i in idx.items()}
    print(counts,flush=True)
    x = torch.tensor(raw)
    # Chunked training-only normalization limits peak memory.
    total = torch.zeros(x.size(1),dtype=torch.float64)
    squares = total.clone()
    for i in idx["train"].split(2048):
        b = x[i].double()
        total += b.sum(0)
        squares += b.square().sum(0)
    mean = total/len(idx["train"])
    std = (squares/len(idx["train"])-mean.square()).clamp_min(1e-10).sqrt().float()
    mean = mean.float()
    x.sub_(mean).div_(std).clamp_(-6,6)
    state = {"freq.mean":mean, "freq.std":std, "weight":torch.tensor(0.)}
    runs = []
    for k, drop in enumerate((.2,.4,.1)):
        weights, info = fit(x, torch.tensor(y,dtype=torch.float32), idx["train"],idx["val"],k,drop)
        state.update(weights)
        runs.append(info)
    del x
    target = out/"archive256.safetensors"
    save_file(state,str(target))
    params = {k[5:]:v.numpy() for k,v in load_file(str(target)).items() if k.startswith("freq.")}
    report = dict(counts_real_synthetic=counts, runs=runs, sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    for s in ("val","test"):
        i = idx[s].numpy()
        scores = np.concatenate([probabilities(raw[b],params) for b in np.array_split(i,20)])
        report[s] = metrics(y[i],scores)
        if s == "test":
            with (out/"predictions.csv").open("w",newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["sha256","synthetic","score"])
                writer.writerows((rows[j]["sha256"],y[j],score) for j,score in zip(i,scores))
    (out/"metrics.json").write_text(json.dumps(report,indent=2))
    print(report,flush=True)


if __name__ == "__main__":
    train()
