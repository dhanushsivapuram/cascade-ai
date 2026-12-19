"""Train and evaluate a transparent risk model on synthetic event histories."""
import random
import json
from pathlib import Path

def generate(count=12000, seed=1729):
    rng=random.Random(seed)
    rows=[]
    for day in range(count):
        stress=rng.random()
        recent=rng.betavariate(2,5)
        overdue=rng.randrange(10)
        utilization=rng.uniform(.4,1)
        probability=min(.98,.02+.35*stress+.25*recent+.025*overdue+.12*utilization)
        rows.append(([stress,recent,overdue,utilization],int(rng.random()<probability)))
    return rows

def evaluate(count=12000):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score,brier_score_loss,average_precision_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    data=generate(count)
    split=int(count*.8)
    x,y=zip(*data[:split])
    tx,ty=zip(*data[split:])
    model=make_pipeline(StandardScaler(),LogisticRegression(max_iter=500,random_state=42))
    model.fit(x,y)
    probabilities=model.predict_proba(tx)[:,1]
    baseline=[sum(y)/len(y)]*len(ty)
    return {"dataset":"synthetic generated observations","train":len(y),"test":len(ty),"roc_auc":round(roc_auc_score(ty,probabilities),4),"average_precision":round(average_precision_score(ty,probabilities),4),"brier":round(brier_score_loss(ty,probabilities),4),"baseline_brier":round(brier_score_loss(ty,baseline),4)}

if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
