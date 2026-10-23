"""Create reproducible patient-level train/validation/test manifests."""
import argparse
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("manifest_csv");p.add_argument("--out",default="split_manifest.csv");p.add_argument("--seed",type=int,default=42);a=p.parse_args()
    df=pd.read_csv(a.manifest_csv)
    first, test = next(GroupShuffleSplit(n_splits=1,test_size=.15,random_state=a.seed).split(df,groups=df.patient_id))
    trainval=df.iloc[first].copy();test_df=df.iloc[test].copy();train,val=next(GroupShuffleSplit(n_splits=1,test_size=.1765,random_state=a.seed).split(trainval,groups=trainval.patient_id))
    trainval.loc[trainval.index[train],"split"]="train";trainval.loc[trainval.index[val],"split"]="validation";test_df["split"]="test"
    pd.concat([trainval,test_df]).sort_index().to_csv(a.out,index=False)

