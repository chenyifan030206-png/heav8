from pathlib import Path
import numpy as np,pandas as pd
A=pd.read_csv('summary.csv').set_index('job')
B=pd.read_csv('interfaces.csv').set_index('job')
D=pd.read_csv('differences.csv')
S=pd.read_csv('subcells.csv').set_index('job')
W=pd.read_csv('witness.csv').set_index('job')
L=pd.read_csv('ledger.csv').set_index('job')
Z=pd.read_csv('actual_steps.csv')
assert set(A.index)==set(B.index)==set(S.index)==set(W.index)
def table(cols,rows):
    return '\n'.join(['| '+' | '.join(cols.split('/'))+' |','|'+'---|'*len(cols.split('/'))]+['| '+' | '.join(row)+' |' for row in rows])
def tab(cols,vals):
    return table('任务/'+cols,[[k]+[f'{series[k]:.{n}f}' for series,n in vals] for k in A.index])
flow=tab('节点固相/1550 K/1650 K/1675 K/切分固相 RMS 峰值/固相速度平方积分占比 %/全场峰速',[(A.Vs,3),(B.V_1550,2),(B.V_1650,2),(B.V_1675,2),(S.rms_max,3),(S.solid_speed2_pct,5),(A.Vmax,2)])
peak=tab('面内 μm/首层 μm/四面体/最多切分/峰温 K/板内峰温 K/液相体积 mm³/最大高度 μm',[(A.med_h*1000,1),(1000*B.median_top_altitude_mm,1),(A.tet,0),(S.ncut,0),(A.Tmax,2),(A.Tbase,2),(A.liq_vol,4),(A.h_mm*1000,1)])
depth=tab('1675 K 下探 μm/1708 K 下探 μm/1708 K 最低高度 μm/1708 K 热层厚度估计 μm/表面下液态节点数',[(A.D1675.abs(),2),(A.D1708.abs(),2),(W.min_low_1708_um,2),(W.max_thick_edge_1708_um,2),(A.max_liq_below_top,0)])
energy=tab('几何增长 mm³/gA 积分 mm³/净输入 J/储热 J/末帧残差 %/全窗最大绝对残差 %/最小单元体积比',[(A.mass_geom,5),(A.mat_vol,4),(A.Qin-A.Qout,4),(A.Estored,4),(A.Eend_pct,3),(A.Emax_pct,3),(A.min_J,4)])
rows=[]
for j,name in [('FS15','新切分项'),('CT02','法向分层'),('CT03','时间步'),('CT04','面内加密'),('CT05','惩罚强度')]:
    if j not in A.index:continue
    r=D[(D.A.isin([j,'CT01']))&(D.B.isin([j,'CT01']))].iloc[0]
    rows.append([name,j]+[f'{v:.3f}' for v in [r.dTpeak,r.dTtrace,r.dT_at_ms,r.dUpeak,r.dUtrace,r.dDtrace_um,r.dh_um]])
diff=table('变动项/与 CT01 对照/峰温差 K/轨迹最大温差 K/发生 ms/峰速差 mm·s⁻¹/轨迹最大速度差 mm·s⁻¹/熔深差 μm/最大高度差 μm',rows)
rows=[]
for k in A.index:
    if k=='FS15':continue
    q=Z[(Z.job==k)&(Z.step>0)]
    r=L.loc[k]
    rows.append([k]+[f'{v:.{n}f}' for v,n in [(r.dof,0),(q.step.max(),0),(q.dt.min()*1e6,3),(q.dt.median()*1e6,1),(q.NLfail.max(),0),(r.solver_s,0),(r.physical_GB,2),(r.disk_bytes/1e6,1)]])
cost=table('任务/自由度/接受步数/最小步长 μs/中位步长 μs/非线性重试/求解 s/物理内存 GB/任务目录 MB',rows)
out=f"""
## 同一窗口的定量结果

每组包含 61 个相同输出时刻，间隔 2 ms。极值按这些时刻分别取最大值，可能发生在不同时刻。表面尺寸为参考顶面半径 1.25 mm 区域内边长的中位数，圆心位于 (0.3, 0) mm。表面积、体积和能量积分均按半模型反射计全域。FS15 单独作为历史基准。

{peak}

### 速度与切分

{flow}

速度单位均为 mm/s。节点固相采用 fL < 10⁻⁵，另三列取 P1 等温面交点处的最大速度模。先插值三个速度分量再求模，未修改速度。仿射速度的模是凸函数，每个切面多边形上的最大值可在顶点取得。

RMS 指每一时刻所有跨相单元冷侧部分合并后，速度模平方的体积平均再开方。表中取其时序最大值。积分占比为 T < 1675 K 区域的速度模平方时空积分除以全域同期积分，包含完全固态单元。两项均使用独立几何子四面体和 P1 速度平方的精确二阶积分。该占比没有乘密度，不称作真实动能。未形成切面时切面 RMS 无定义。

### 网格、时间与约束敏感性

{diff}

以上为绝对差。轨迹列在输出时刻对齐全域峰值后取最大差。对比条件由 [源码与网格核对](isolated.json) 检查，只有指定项允许不同。非线性失败后的缩步会使实际步长序列不同，两级差检验无法用作渐近误差界。

### 热层与熔深

{depth}

z=0 为原板面。下探深度计算网格边与对应等温面的全部交点和超过阈值的节点，找最深的负 z。热层厚度按交点与同一水平坐标上方自由表面的最大竖直距离估算。表面下完全液态节点定义为参考面以下且 fL ≥ 0.99 的节点，取一帧中的最大数量。热层厚度和 1675 K 下探都不能替代 1708 K 的基板熔深。无板内液相线交点时，几何下探记为零，物理熔深不可辨识。

### 守恒与几何

{energy}

全窗最低 {A.Tmin.min():.5f} K，吸收功率最大相对偏差 {A.Perr_pct.max():.5f}%。几何供料目标 2.4 mm³。gA 为平滑材料权重，未进行质量分数守恒输运。几何增加量接近供料量不能免除材料体积检查。相对焓储热已包含新增域升焓，热平衡按累计吸收减对流、辐射与底损核算，未再次扣除冷料升焓。相对残差按累计吸收归一化，t=0 不作除法。

### 实际成本与重试

{cost}

[原始实际步长](actual_steps.csv) · [求解及复开台账](ledger.csv) · [输出核验](verification.log) · [哈希清单](SHA256SUMS.txt)
"""
Path('tables.md').write_text(out,encoding='utf8')

