"""Train a CPU ensemble on the training split only. Run prepare_spectrum.py first."""
import csv, json
import numpy as np
import torch
from torch import nn
from sklearn.metrics import confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split
from prepare_spectrum import cache, out

torch.set_num_threads(4)
data = np.load(cache/"spectrumTrain.npz")
x,y = data["x"], data["y"]
train,val = train_test_split(np.arange(len(y)),test_size=.15,random_state=42,stratify=y)
print("training",len(train),"validation",len(val),flush=True)
mean = x[train].mean(0)
std = x[train].std(0).clip(1e-5)
X = torch.from_numpy(((x-mean)/std).clip(-6,6))
Y = torch.from_numpy(y).float()
params = dict(mean=mean,std=std)
validation = {}
outputs = []
for k,drop in enumerate([.2,.4,.1]):
    torch.manual_seed(73+k)
    model = nn.Sequential(nn.Linear(X.size(1),128),nn.ReLU(),nn.Dropout(drop),
                          nn.Linear(128,32),nn.ReLU(),nn.Dropout(.2),nn.Linear(32,1))
    opt = torch.optim.AdamW(model.parameters(),lr=.001)
    best = float("inf")
    for epoch in range(35):
        model.train()
        for i in torch.as_tensor(train)[torch.randperm(len(train))].split(256):
            opt.zero_grad()
            loss = nn.functional.binary_cross_entropy_with_logits(model(X[i]).flatten(),Y[i])
            loss.backward()
            opt.step()
        model.eval()
        with torch.inference_mode():
            logits = model(X[val]).flatten()
            loss = nn.functional.binary_cross_entropy_with_logits(logits,Y[val]).item()
            if loss < best:
                best, step = loss, epoch
                pred = logits.numpy().copy()
                for j,layer in enumerate((model[0],model[3],model[6])):
                    params[f"w{k}{j}"] = layer.weight.detach().numpy().copy()
                    params[f"b{k}{j}"] = layer.bias.detach().numpy().copy()
        if epoch-step >= 5: break
    outputs.append(pred)
    validation[k]=dict(epoch=step+1,loss=best,accuracy=float(((pred>=0)==y[val]).mean()))
    print(k,validation[k],flush=True)
avg=np.mean(outputs,axis=0)
validation["ensemble"]=dict(accuracy=float(((avg>=0)==y[val]).mean()),auc=roc_auc_score(y[val],avg))
print(validation["ensemble"],flush=True)
np.savez_compressed(cache/"spectrum.npz",**params)
(out/"training.json").write_text(json.dumps(dict(training=len(train),validation=len(val),metrics=validation),indent=2))
with (out/"split.csv").open("w",newline="") as f:
    w=csv.writer(f)
    w.writerow(["sha256","label","split"])
    keys=data["keys"]
    for name,indices in [("train",train),("validation",val)]:
        w.writerows((keys[i],y[i],name) for i in indices)
