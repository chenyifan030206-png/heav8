from pathlib import Path
import csv,json
p=Path('qa/R02_review')
def rows(f):
    return list(csv.DictReader((p/(f+'.csv')).open()))
def tag(r):return r['job'].replace('R02_A01_','').replace('R02_A02_','A02_')
def n(x,d=5,m=1):return f'{float(x)*m:.{d}f}' if x not in ('',None,'NA') else '—'
out=[]
def line(s=''):out.append(s)
def table(fields):
    line();line('| '+' | '.join(fields.split())+' |');line('|'+'---|'*len(fields.split()))
def row(*v):line('| '+' | '.join(str(x) for x in v)+' |')
ledger=rows('ledger')
heat=rows('heat')
peaks=rows('peaks')
line('## 数值结果')
line('温度单位为 K，每个极值后括号内为首次记录的时刻（ms）。原始 A 包括未出生域。各极值三维坐标见[极值坐标与时刻](../qa/R02_review/peaks.csv)。')
table('任务 基板最低 筛选A最低 原始A最低 基板最高 筛选A最高 原始A最高')
for r in heat:
    a=[v for v in peaks if tag(v)==tag(r)]
    row(tag(r),*[n(v['K'],5)+' ('+n(v['s'],4,1000)+')' for v in a])
line()
line('下表按原始空间积分算入热，正号表示入域。关光时只评价绝对残差。')
table('任务 吸收J 外界净入J 储能增量J 冷料内部项J 有符号残差J 残差% 体积/目标mm³')
for r in heat:
    row(tag(r),*[n(r[k],7) for k in ['Ein_J','net_nonlaser_J','deltaE_J','correction_J','residual_J']],n(r['relative'],5,100),n(r['end_mm3'],7)+' / '+n(r['target_mm3'],7))
line()
line('分域导热耗散按新增量 / 原量列出，单位 J·K。空白比值表示未施加修正或分母接近零。温度阈值列取基板空间峰值首次向上穿越时刻。')
table('任务 基板新增/原量 A新增/原量 基板% A% 总比值% 1675K时刻ms 1708K时刻ms')
for r in heat:
    row(tag(r),*[n(r['diff'+d+'_JK'],6)+' / '+n(r['phys'+d+'_JK'],6) for d in ['domSS','domA']],*[n(r[k],4,100) for k in ['ratio_domSS','ratio_domA','added_to_physical_dissipation']],n(r['cross1675_ms'],3),n(r['cross1708_ms'],3))
line()
line('## 执行记录')
line('短窗审核标记沿用脚本输出。star 和 info 是只读诊断，needs_validation 仅代表桥取得文件。复开任务不重新求解。网格同一性按 MPH 内 mesh1.mphbin 的 SHA-256 比较。每次源码、模型、网格和两份日志的完整 SHA-256 见[任务台账](../qa/R02_review/ledger.csv)。')
table('任务 状态 自由度 最小质量 存储时刻数 最大步µs Tfail/NLfail 求解/批处理s 源码SHA前12位')
for r in ledger:
    z=next((v for v in heat if tag(v)==tag(r)),{})
    row('['+tag(r)+'](../jobs/'+r['job']+'/)',r['status'],r['dof'] or '—',r['quality'] or '—',z.get('samples','—'),n(z.get('max_dt_s'),3,1e6),(r['Tfail']+'/'+r['NLfail']) if r['Tfail'] else '—',(r['solve_s'] or '—')+'/'+(r['batch_s'] or '—'),r['source'][:12])
line()
line('各项[逐次能量和步长](../qa/R02_review/heat.csv)、[入口热史摘要](../qa/R02_review/entries.csv)、[同时间对齐差值](../qa/R02_review/aligned.csv)以及各任务 qa/R02_前缀_任务名 目录中的 history.csv、probe_history.csv、extrema.csv 和 report.json 可独立复核。')
(p/'tables.md').write_text('\n'.join(out),encoding='utf8')

