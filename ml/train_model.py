import os, json
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
import joblib

rng=np.random.default_rng(42)
n=22000
normal=rng.normal(0,1,(int(n*.82),12))
normal[:,0]=rng.normal(180,150,(len(normal)))
normal[:,1]=rng.integers(0,3,len(normal));normal[:,2]=rng.integers(0,2,len(normal))
normal[:,3]=rng.integers(0,2,len(normal));normal[:,4]=rng.integers(0,2,len(normal))
normal[:,7]=rng.normal(1800,1000,len(normal))
fraud=rng.normal(0,1.7,(int(n*.18),12))
fraud[:,0]=rng.choice(rng.uniform(400,2200,int(len(fraud))),len(fraud))
fraud[:,1]=rng.integers(3,9,len(fraud));fraud[:,2]=rng.integers(2,8,len(fraud))
fraud[:,3]=rng.integers(3,8,len(fraud));fraud[:,4]=rng.integers(3,7,len(fraud))
fraud[:,5]=rng.integers(2,5,len(fraud));fraud[:,6]=rng.integers(5,12,len(fraud))
fraud[:,7]=rng.integers(0,24,len(fraud));fraud[:,8]=rng.integers(0,2,len(fraud))
fraud[:,9]=rng.integers(0,2,len(fraud));fraud[:,10]=rng.integers(0,2,len(fraud))
X=np.vstack([normal,fraud])
y=np.array([0]*len(normal)+[1]*len(fraud))
trainX,testX,trainy,testy=train_test_split(X,y,test_size=.25,random_state=42,stratify=y)
model=make_pipeline(StandardScaler(),LogisticRegression(max_iter=500,class_weight="balanced"))
model.fit(trainX,trainy)
iso=IsolationForest(n_estimators=100,contamination=.18,random_state=42)
iso.fit(X)
probs=model.predict_proba(testX)[:,1];pred=(probs>=.5).astype(int)
cm=confusion_matrix(testy,pred).tolist()
precision=precision_score(testy,pred,zero_division=0)
recall=recall_score(testy,pred,zero_division=0)
f1=f1_score(testy,pred,zero_division=0)
roc=roc_auc_score(testy,probs)
fp=cm[0][1]/(cm[0][1]+cm[0][0]) if cm[0][1]+cm[0][0] else 0
here=os.path.dirname(__file__)
joblib.dump(model,os.path.join(here,"fraud_model.joblib"))
joblib.dump(iso,os.path.join(here,"isolation_forest.joblib"))
names=["amount","txns_5m","ip_5m","card_5m","cards_15m","users_card_24h","failed_10m",
       "account_age_hours","billing_shipping_mismatch","billing_ip_mismatch","disposable_email","amount_zscore"]
lr=model.named_steps["logisticregression"]
importance=sorted([{"feature":n,"importance":round(float(abs(c)),4)} for n,c in zip(names,lr.coef_[0])],
                  key=lambda x:x["importance"],reverse=True)
metrics={"precision":round(float(precision),4),"recall":round(float(recall),4),"f1":round(float(f1),4),
         "roc_auc":round(float(roc),4),"confusion_matrix":cm,"false_positive_rate":round(float(fp),4),
         "feature_importance":importance}
with open(os.path.join(here,"model_metrics.json"),"w") as f:json.dump(metrics,f)
print(json.dumps(metrics))
