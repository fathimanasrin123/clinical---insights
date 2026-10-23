"""Evaluate saved scores without inventing metrics.

CSV columns: patient_id, label, target (0/1), score (0..1), threshold.
"""
import argparse
import json
import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, roc_auc_score


def evaluate(frame):
    output = {}
    for label, rows in frame.groupby("label"):
        target = rows.target.astype(int)
        predicted = (rows.score >= rows.threshold).astype(int)
        tn, fp, fn, tp = confusion_matrix(target, predicted, labels=[0,1]).ravel()
        precision, recall, f1, _ = precision_recall_fscore_support(target, predicted, average="binary", zero_division=0)
        output[label] = {"n":len(rows),"precision":precision,"recall_sensitivity":recall,"f1":f1,"specificity":tn/(tn+fp) if tn+fp else None,"roc_auc":roc_auc_score(target,rows.score) if target.nunique()==2 else None,"confusion_matrix":{"tn":int(tn),"fp":int(fp),"fn":int(fn),"tp":int(tp)}}
    return output


if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("predictions_csv");p.add_argument("--out",default="evaluation.json");a=p.parse_args()
    frame=pd.read_csv(a.predictions_csv)
    if frame.patient_id.isna().any(): raise SystemExit("patient_id is required to verify patient-level separation")
    with open(a.out,"w") as f: json.dump(evaluate(frame),f,indent=2)

