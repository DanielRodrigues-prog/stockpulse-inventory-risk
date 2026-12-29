"""Evaluate causal risk scores on forward-known labels, never fit to holdout."""
import numpy as np
import pandas as pd

def ranking_metrics(target, scores):
    """Average precision and ROC-AUC with tie-aware calculations.
    Top-decile precision uses fractional membership at a ties boundary.
    """
    frame=pd.DataFrame({'y':np.asarray(target,dtype=int),'s':np.asarray(scores,dtype=float)})
    positives=int(frame.y.sum());n=len(frame);negatives=n-positives
    if positives==0 or negatives==0 or n==0:
        return {'average_precision':None,'roc_auc':None,'top_decile_precision':None,'top_decile_recall':None,'prevalence':positives/n if n else None,'observations':n}
    groups=frame.groupby('s',sort=True).y.agg(['sum','count']).sort_index(ascending=False)
    cum_pos=groups['sum'].cumsum();cum_n=groups['count'].cumsum()
    ap=float(((groups['sum']/positives)*(cum_pos/cum_n)).sum())
    ranks=frame.s.rank(method='average')
    auc=float((ranks[frame.y==1].sum()-positives*(positives+1)/2)/(positives*negatives))
    k=max(1,int(np.ceil(n*.10)))
    remaining=k;tp=0.0
    for row in groups.itertuples():
        take=min(remaining,row.count)
        tp+=take*row.sum/row.count
        remaining-=take
        if remaining==0: break
    return {'average_precision':ap,'roc_auc':auc,'top_decile_precision':tp/k,'top_decile_recall':tp/positives,
            'prevalence':positives/n,'observations':n}

def validate_risk(frame, horizon=7):
    """Predict whether any new units will be delayed over next seven days.
    Existing backlog at t is allowed as a causal baseline; delayed units at t are excluded from the label.
    """
    if type(horizon) is not int or horizon < 1:
        raise ValueError('horizon must be a positive whole number of days')
    data=frame.sort_values(['seed','policy','sku','site_id','day']).copy()
    group=data.groupby(['seed','policy','sku','site_id'],sort=False)
    data['future_delay']=group.delayed_units.transform(lambda s:s.shift(-1).iloc[::-1].rolling(horizon,min_periods=horizon).sum().iloc[::-1])
    eligible=data.dropna(subset=['future_delay']).copy()
    eligible['future_risk']=(eligible.future_delay>0).astype(int)
    # Scores are deterministic, not trained or threshold-tuned on the holdout.
    outputs=[]
    for seed,policy in data[['seed','policy']].drop_duplicates().itertuples(index=False,name=None):
        g=eligible[(eligible.seed==seed)&(eligible.policy==policy)]
        candidates={'coverage_gap':g.coverage_risk,'backlog_baseline':g.closing_backlog,
                    'inverse_stock_days_baseline':-g.closing_onhand/np.maximum(.1,g.rolling_daily_demand)}
        for name,s in candidates.items():
            outputs.append({'seed':int(seed),'policy':policy,'score':name,**ranking_metrics(g.future_risk,s)})
    return pd.DataFrame(outputs)
