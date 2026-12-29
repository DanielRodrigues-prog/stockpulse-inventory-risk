from pathlib import Path
import json
import sqlite3
import pandas as pd
import os
import tempfile
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "stockpulse-mpl"))
os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "stockpulse-cache"))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

COLORS={'fixed_rop':'#93a4bb','adaptive_fefo':'#32dfa9'}
LABELS={'fixed_rop':'Fixed reorder','adaptive_fefo':'Expiry-aware'}

def chart_image(conn, summary, dest):
    data=pd.read_sql_query("SELECT day,policy,SUM(demand_units) demand,SUM(immediate_units) immediate,SUM(expiry_cost_brl) expired,SUM(cost_proxy_brl) cost,SUM(closing_backlog) backlog FROM mart_daily GROUP BY day,policy ORDER BY day",conn)
    t=pd.read_sql_query("SELECT policy,fill_rate,expiry_cost_brl,cost_proxy_brl FROM mart_policy",conn).set_index('policy')
    fig=plt.figure(figsize=(14,8),facecolor='#081522',layout='constrained')
    gs=fig.add_gridspec(3,4,height_ratios=[.65,1.5,1.4])
    cards=[('IMMEDIATE FILL',f"{100*t.loc['adaptive_fefo','fill_rate']:.1f}%",f"Fixed: {100*t.loc['fixed_rop','fill_rate']:.1f}%"),('EXPIRY LOSS',f"BRL {t.loc['adaptive_fefo','expiry_cost_brl']/1000:,.0f}k",f"Fixed: {t.loc['fixed_rop','expiry_cost_brl']/1000:,.0f}k"),('COST PROXY',f"BRL {t.loc['adaptive_fefo','cost_proxy_brl']/1000:,.0f}k",f"Fixed: {t.loc['fixed_rop','cost_proxy_brl']/1000:,.0f}k"),('DATA QUALITY',f"{summary['data_quality']['accepted_rows']:,}",f"{summary['data_quality']['rejected_rows']} quarantined")]
    for i,(header,value,sub) in enumerate(cards):
        ax=fig.add_subplot(gs[0,i]); ax.set_facecolor('#102438')
        ax.set_xticks([]);ax.set_yticks([])
        for s in ax.spines.values(): s.set_visible(False)
        ax.text(.08,.75,header,fontsize=9,color='#94a9c1',transform=ax.transAxes,weight='bold')
        ax.text(.08,.37,value,fontsize=18,color='#f0f8ff',transform=ax.transAxes,weight='bold')
        ax.text(.08,.11,sub,fontsize=10,color='#32dfa9',transform=ax.transAxes)
    plots=[(fig.add_subplot(gs[1,:2]),'Weekly immediate fill rate','%'),(fig.add_subplot(gs[1,2:]),'Cumulative expiry loss','BRL thousands'),(fig.add_subplot(gs[2,:2]),'Total open backlog','Units'),(fig.add_subplot(gs[2,2:]),'Cumulative decision cost proxy','BRL thousands')]
    for policy,g in data.groupby('policy'):
        c=COLORS[policy]; lab=LABELS[policy]
        plots[0][0].plot(g.day,100*g.immediate.rolling(7,min_periods=1).sum()/g.demand.rolling(7,min_periods=1).sum(),color=c,label=lab,lw=1.8)
        plots[1][0].plot(g.day,g.expired.cumsum()/1000,color=c,label=lab,lw=1.8)
        plots[2][0].plot(g.day,g.backlog,color=c,label=lab,lw=1.8)
        plots[3][0].plot(g.day,g.cost.cumsum()/1000,color=c,label=lab,lw=1.8)
    for ax,title,unit in plots:
        ax.set_facecolor('#102438'); ax.set_title(title,loc='left',color='#f0f8ff',fontsize=11,weight='bold')
        ax.set_ylabel(unit,color='#94a9c1',fontsize=9); ax.set_xlabel('Day index (holdout)',color='#94a9c1',fontsize=8)
        ax.tick_params(colors='#94a9c1',labelsize=8); ax.grid(alpha=.18,color='#94a9c1');ax.spines[['top','right']].set_visible(False)
        ax.spines[['left','bottom']].set_color('#425a70');ax.legend(frameon=False,labelcolor='#d6e4f2',fontsize=8)
    fig.suptitle('STOCKPULSE   /   Inventory risk & policy evaluation',color='#f0f8ff',fontsize=21,weight='bold',x=.02,ha='left')
    fig.savefig(dest,dpi=135,facecolor=fig.get_facecolor()); plt.close(fig)

HTML_TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>StockPulse | Inventory Intelligence</title>
<style>
:root{color-scheme:dark;--bg:#081522;--panel:#102438;--ink:#f0f8ff;--muted:#9fb3c8;--accent:#32dfa9;--border:#233d53}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,sans-serif}
main{max-width:1440px;margin:auto;padding:38px 30px 60px}
header{display:flex;justify-content:space-between;gap:20px;align-items:flex-start;border-bottom:1px solid var(--border);padding-bottom:20px}
.kicker{font-size:11px;font-weight:800;letter-spacing:2.5px;color:var(--accent)}h1{font-size:32px;letter-spacing:-1.1px;margin:7px 0}h2{font-size:17px;margin:0 0 14px}p{margin:4px 0;color:var(--muted)}
.badge{background:#0e403a;color:#75f4ca;border:1px solid #1d6257;border-radius:20px;padding:6px 14px;white-space:nowrap;font-size:11px;font-weight:700}
.filters{display:flex;gap:15px;align-items:center;margin:22px 0;flex-wrap:wrap;color:var(--muted)}
select{background:var(--panel);color:var(--ink);border:1px solid var(--border);border-radius:8px;padding:8px 12px;font:inherit}
.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.card,.panel{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:20px}
.card small{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:1px;font-weight:700}
.metric{overflow-wrap:anywhere;font-size:28px;font-weight:800;margin:8px 0;letter-spacing:-1px}.compare{color:var(--muted);font-size:12px}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:16px 0}.panel{min-width:0}
.legend{color:var(--muted);font-size:11px;display:flex;gap:15px}.line{width:16px;height:3px;background:#93a4bb;display:inline-block;vertical-align:middle;margin-right:5px}.line.adaptive{background:#32dfa9}
svg{width:100%;height:auto;display:block;overflow:visible;margin-top:8px}
.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:13px}td,th{text-align:left;padding:11px;border-bottom:1px solid var(--border)}
th{color:var(--muted);font-size:11px;text-transform:uppercase}td.num{text-align:right;font-variant-numeric:tabular-nums}
.risk{display:inline-block;padding:3px 8px;background:#273d50;border-radius:6px}.risk.high{background:#50352c;color:#ffc3aa}
.note{padding:17px 0;color:var(--muted);font-size:12px}
.foot{border-top:1px solid var(--border);margin-top:24px;padding-top:20px;display:flex;gap:10px;justify-content:space-between;color:var(--muted)}
@media(max-width:780px){main{padding:20px 12px}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.charts{grid-template-columns:minmax(0,1fr)}h1{font-size:25px}header{flex-wrap:wrap}.metric{font-size:22px}}
</style></head><body><main>
<header><div><div class="kicker">STOCKPULSE / DECISION INTELLIGENCE</div><h1>Industrial inventory control room</h1><p>FEFO allocation, shelf-life exposure and inventory policy evaluation.</p></div><div class="badge">SYNTHETIC DATA · OFFLINE DEMO</div></header>
<div class="filters"><strong>PRIMARY SCENARIO</strong><label>Site <select id="site"><option value="">All sites</option></select></label><label>Product family <select id="family"><option value="">All families</option></select></label><span id="scope"></span></div>
<p class="note" id="verdict" role="status"></p><div class="cards" id="cards"></div>
<div class="charts">
<section class="panel"><h2>Immediate service by week</h2><div class="legend"><span><i class="line"></i> Fixed reorder</span><span><i class="line adaptive"></i> Expiry-aware</span></div><div id="service"></div></section>
<section class="panel"><h2>Cumulative expiry exposure</h2><div class="legend"><span><i class="line"></i> Fixed reorder</span><span><i class="line adaptive"></i> Expiry-aware</span></div><div id="expiry"></div></section>
<section class="panel"><h2>Decision cost proxy, cumulative</h2><div class="legend"><span><i class="line"></i> Fixed reorder</span><span><i class="line adaptive"></i> Expiry-aware</span></div><div id="cost"></div></section>
<section class="panel"><h2>Backlog, end of week</h2><div class="legend"><span><i class="line"></i> Fixed reorder</span><span><i class="line adaptive"></i> Expiry-aware</span></div><div id="backlog"></div></section></div>
<section class="panel"><h2>Risk queue · last holdout day</h2><p>Default view: low stock days under the fixed policy. Compare rankings and examine the validation metrics below.</p><div class="filters"><label>Policy <select id="riskPolicy"><option value="fixed_rop">Fixed reorder</option><option value="adaptive_fefo">Expiry-aware</option></select></label><label>Rank by <select id="riskRank"><option value="stock_days">Lowest stock days</option><option value="coverage_risk">Highest coverage gap</option><option value="aging_value_brl">Highest aging value</option></select></label></div><p id="riskScope" class="note" aria-live="polite"></p><div class="tablewrap"><table><thead><tr><th>SKU</th><th>Site</th><th>Family</th><th>On hand</th><th>Backlog</th><th>14d aging</th><th>Orders</th><th>Stock days</th><th>Gap ratio</th><th>Review recommendation</th></tr></thead><tbody id="risk"></tbody></table></div></section>
<div class="charts"><section class="panel"><h2>Replicated evaluation</h2><p>Paired scenario differences (expiry-aware minus fixed). 95% scenario-bootstrap intervals; illustrative simulation, not causal proof.</p><div class="tablewrap"><table><thead><tr><th>Metric</th><th>Mean difference</th><th>95% interval</th></tr></thead><tbody id="uncertainty"></tbody></table></div></section>
<section class="panel"><h2>Pipeline audit</h2><div id="audit"></div><p class="note">Demand ingestion is append-only with a stable source row. Invalid events are rejected, not silently repaired. Both policies share identical inputs and potential lead-time draws.</p></section></div>
<section class="panel"><h2>Forward-looking risk validation · fixed policy</h2><p>Targets: any newly delayed unit over the following seven days. Scores use only the current information; they are not calibrated probabilities.</p><div class="tablewrap"><table><thead><tr><th>Ranking method</th><th>Average precision</th><th>ROC-AUC</th><th>Precision in top decile</th><th>Event prevalence</th></tr></thead><tbody id="validation"></tbody></table></div></section><div class="foot"><span>StockPulse · public portfolio simulation · no employer data</span><span id="seed"></span></div>
</main><script>
const DATA = __DATA__;
const fmt = (x,d=0)=>Number(x).toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:d});
const money=x=>'BRL '+fmt(x);
const $=id=>document.getElementById(id);
const esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const delta=DATA.ci.fill_rate.mean_delta,costDelta=DATA.ci.cost_proxy_brl.mean_delta;
$('verdict').textContent='EXPERIMENT RESULT · Challenger minus fixed: '+fmt(100*delta,2)+' pp immediate fill, '+money(costDelta)+' cost proxy. '+(delta<0&&costDelta>0?'KEEP FIXED POLICY · Challenger loses on both measures; do not roll out.':'Assess service/cost tradeoffs before any rollout.')+' Synthetic results only.';
const palette={fixed_rop:'#93a4bb',adaptive_fefo:'#32dfa9'};
const policyNames={fixed_rop:'Fixed',adaptive_fefo:'Expiry-aware'};
const options=(id,key)=>{[...new Set(DATA.weekly.map(r=>r[key]))].sort().forEach(v=>{let el=document.createElement('option');el.value=v;el.textContent=v;$(id).append(el)})};
options('site','site_id');options('family','family');
function graph(id,series,yFormat){
 const W=600,H=220,L=66,R=13,T=15,B=32;
 let all=Object.values(series).flat().filter(Number.isFinite),max=Math.max(...all,1),min=0;
 if(id==='service')max=100;
 let n=Math.max(...Object.values(series).map(v=>v.length),1);
 let y=v=>T+(H-T-B)*(max-v)/(max-min);
 let x=i=>L+(W-L-R)*i/Math.max(1,n-1);
 let svg='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+id+' chart">';
 for(let k=0;k<=4;k++){let val=max*k/4,yy=y(val);svg+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'" stroke="#30485b" stroke-dasharray="3 5"/><text x="'+(L-7)+'" y="'+(yy+4)+'" fill="#9fb3c8" text-anchor="end" font-size="10">'+yFormat(val)+'</text>'}
 for(let k=0;k<5;k++){let i=Math.floor((n-1)*k/4);svg+='<text x="'+x(i)+'" y="'+(H-10)+'" fill="#9fb3c8" font-size="10" text-anchor="middle">W'+(i+1)+'</text>'}
 Object.keys(series).forEach(p=>{let pts=series[p].map((v,i)=>x(i)+','+y(v)).join(' ');svg+='<polyline points="'+pts+'" fill="none" stroke="'+palette[p]+'" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'});
 $(id).innerHTML=svg+'</svg>';
}
function sum(rows,key){return rows.reduce((a,r)=>a+Number(r[key]||0),0)}
function update(){
 const site=$('site').value,family=$('family').value;
 const selected=DATA.weekly.filter(r=>(!site||site===r.site_id)&&(!family||family===r.family));
 $('scope').textContent='Seed '+DATA.seed+' · '+DATA.holdout+' holdout days · '+(site||'All sites')+' · '+(family||'All families')+' · Overall experiment verdict remains global';
 const weeks=[...new Set(selected.map(r=>r.week))].sort((a,b)=>a-b);
 let series={service:{},expiry:{},cost:{},backlog:{}}, totals={};
 for(const p of Object.keys(palette)){
  const rs=selected.filter(r=>r.policy===p);let cumulativeExpiry=0,cumulativeCost=0;
  series.service[p]=[];series.expiry[p]=[];series.cost[p]=[];series.backlog[p]=[];
  for(const wk of weeks){const wr=rs.filter(r=>r.week===wk);
   series.service[p].push(100*sum(wr,'immediate')/Math.max(1,sum(wr,'demand')));
   cumulativeExpiry+=sum(wr,'expiry');series.expiry[p].push(cumulativeExpiry);
   cumulativeCost+=sum(wr,'cost');series.cost[p].push(cumulativeCost);
   series.backlog[p].push(sum(wr,'backlog'));
  }
  totals[p]={fill:100*sum(rs,'immediate')/Math.max(1,sum(rs,'demand')),expiry:sum(rs,'expiry'),cost:sum(rs,'cost'),backlog:series.backlog[p].at(-1)||0};
 }
 const a=totals.adaptive_fefo,b=totals.fixed_rop;
 $('cards').innerHTML=selected.length?[['Immediate fill',fmt(a.fill,1)+'%', 'Fixed: '+fmt(b.fill,1)+'%'],
 ['Expiry loss',money(a.expiry),'Fixed: '+money(b.expiry)],['Decision cost proxy',money(a.cost),'Fixed: '+money(b.cost)],
 ['Open backlog',fmt(a.backlog)+' units','Fixed: '+fmt(b.backlog)+' units']].map(([h,v,c])=>'<article class="card"><small>'+h+'</small><div class="metric">'+v+'</div><div class="compare">'+c+'</div></article>').join(''):'<article class="card"><small>No matching records</small><div class="metric">N/A</div><div class="compare">Select another site or product family.</div></article>';
 if(!selected.length){for(const id of ['service','expiry','cost','backlog'])$(id).textContent='No matching records';}else {
 graph('service',series.service,v=>fmt(v)+'%');graph('expiry',series.expiry,v=>fmt(v/1000)+'k');graph('cost',series.cost,v=>fmt(v/1000)+'k');graph('backlog',series.backlog,v=>fmt(v));}
 const queue=DATA.risk.filter(r=>r.policy===$('riskPolicy').value&&(!site||r.site_id===site)&&(!family||r.family===family));
 $('riskScope').textContent=fmt(Math.min(14,queue.length))+' of '+fmt(queue.length)+' matches · '+policyNames[$('riskPolicy').value]+' · manual review, not purchase advice';
 $('risk').innerHTML=queue.length?queue.sort((a,b)=>{const k=$('riskRank').value;return (k==='stock_days'?a[k]-b[k]:b[k]-a[k])||String(a.site_id).localeCompare(String(b.site_id))||String(a.sku).localeCompare(String(b.sku))}).slice(0,14).map(r=>'<tr><td>'+esc(r.sku)+'</td><td>'+esc(r.site_id)+'</td><td>'+esc(r.family)+'</td><td class="num">'+fmt(r.closing_onhand)+'</td><td class="num">'+fmt(r.closing_backlog)+'</td><td class="num">'+fmt(r.aging_units_14d)+'</td><td class="num">'+fmt(r.outstanding_order_units)+'</td><td class="num">'+fmt(r.stock_days,1)+'</td><td class="num"><span class="risk '+(r.coverage_risk>0.5?'high':'')+'">'+fmt(r.coverage_risk,2)+'</span></td><td>'+esc(r.closing_backlog>0?'Check open backlog and replenishment':r.aging_units_14d>0?'Review expiring lots and FEFO options':r.coverage_risk>0.5?'Review coverage and lead-time risk':'Monitor; no immediate signal')+'</td></tr>').join(''):'<tr><td colspan="10">No risk records for these filters.</td></tr>';
}
const names={fill_rate:'Immediate fill',cost_proxy_brl:'Cost proxy',expiry_cost_brl:'Expiry loss',holding_cost_brl:'Holding cost',avg_onhand:'Mean on-hand per SKU-site-day'};
function diff(key,n){return key==='fill_rate'?fmt(100*n,2)+' pp':key==='avg_onhand'?fmt(n,2):money(n)}
$('uncertainty').innerHTML=Object.entries(DATA.ci).map(([k,v])=>'<tr><td>'+names[k]+'</td><td>'+diff(k,v.mean_delta)+'</td><td>'+diff(k,v.ci_low)+' to '+diff(k,v.ci_high)+'</td></tr>').join('');
const riskLabels={coverage_gap:'Coverage gap',backlog_baseline:'Current backlog',inverse_stock_days_baseline:'Inverse stock days'};const opt=n=>n===null?'N/A':fmt(n,3);$('validation').innerHTML=DATA.validation.filter(r=>r.policy==='fixed_rop').map(r=>'<tr><td>'+riskLabels[r.score]+'</td><td>'+opt(r.average_precision)+'</td><td>'+opt(r.roc_auc)+'</td><td>'+opt(r.top_decile_precision)+'</td><td>'+opt(r.prevalence)+'</td></tr>').join('');
const dq=DATA.dq;
$('audit').innerHTML='<p><strong>'+fmt(dq.accepted_rows)+'</strong> accepted demand events</p><p><strong>'+fmt(dq.rejected_rows)+'</strong> quarantined · '+Object.entries(dq.rejection_reasons).map(([k,v])=>esc(k.replaceAll('_',' '))+': '+fmt(v)).join(' · ')+'</p><p><strong>'+Object.values(dq.checks).filter(Boolean).length+'/'+Object.keys(dq.checks).length+'</strong> data quality checks passed</p>';
$('seed').textContent=DATA.replications+' paired scenarios · day-index '+DATA.start+'–'+DATA.end;
$('site').onchange=update;$('family').onchange=update;$('riskPolicy').onchange=update;$('riskRank').onchange=update;update();
</script></body></html>'''

def build_report(conn: sqlite3.Connection, summary:dict, dest:Path):
    weekly=pd.read_sql_query("""WITH base AS (
      SELECT CAST((day-?)/7 AS INTEGER) AS week, day,policy,site_id,family,demand_units,immediate_units,expiry_cost_brl,cost_proxy_brl,closing_backlog
      FROM mart_daily
    ), grouped AS (
      SELECT week,policy,site_id,family,SUM(demand_units) demand,SUM(immediate_units) immediate,
      SUM(expiry_cost_brl) expiry,SUM(cost_proxy_brl) cost, MAX(day) last_day
      FROM base GROUP BY week,policy,site_id,family)
    SELECT g.week,g.policy,g.site_id,g.family,g.demand,g.immediate,g.expiry,g.cost,b.closing_backlog AS backlog
    FROM grouped g JOIN base b ON b.week=g.week AND b.policy=g.policy AND b.site_id=g.site_id AND b.family=g.family AND b.day=g.last_day
    ORDER BY g.week,g.policy,g.site_id,g.family""",conn,params=(summary['config']['training_days'],))
    risk=pd.read_sql_query("SELECT * FROM mart_risk_snapshot ORDER BY coverage_risk DESC,aging_value_brl DESC",conn)
    embed={'seed':summary['config']['seed'],'holdout':summary['config']['days']-summary['config']['training_days'],'start':summary['config']['training_days'],'end':summary['config']['days']-1,'replications':summary['config']['replications'],'weekly':weekly.to_dict('records'),'risk':risk.to_dict('records'),'ci':summary['paired_differences'],'validation':summary['risk_validation_primary'],'dq':summary['data_quality']}
    dest.write_text(HTML_TEMPLATE.replace('__DATA__',json.dumps(embed,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')),encoding='utf-8')
