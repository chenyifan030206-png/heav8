import pandas as pd,numpy as np
from pathlib import Path
def table(head,rows):
    return '\n'.join(['| '+' | '.join(head.split('/'))+' |','|'+'---|'*len(head.split('/'))]+['| '+' | '.join(row)+' |' for row in rows])
a=pd.read_csv("summary.csv").set_index('job');b=pd.read_csv("interfaces.csv").set_index('job')
l=pd.read_csv("ledger.csv").set_index('job');w=pd.read_csv("witness.csv").set_index('job')
d=pd.read_csv('differences.csv')
assert list(a.index)==list(b.index)==list(w.index)
def tab(s,cols):
    return table('任务/'+s,[[k]+[f'{f[k]:.{n}f}' for f,n in cols]for k in a.index])
def tables():
    fields=tab("表面边长 mm/首层高 mm/四面体/峰温 K/原板内最高 K/最大速度 mm·s⁻¹/液相体积 mm³/最高表面 mm",[(a.med_h,3),(b.median_top_altitude_mm,3),(a.tet,0),(a.Tmax,2),(a.Tbase,2),(a.Vmax,2),(a.liq_vol,4),(a.h_mm,4)])
    leak=tab("固态节点/全固相邻域/1675 K/1650 K/1550 K/1650 K 相对峰速 %/表面下完全液态节点",[(a.Vs,3),(a.Vbulk,3),(b.V_1675,2),(b.V_1650,2),(b.V_1550,2),(b.V1650_relative_pct,2),(a.max_liq_below_top,0)])
    depth=tab("下探原板 μm/1708 K 最低高度 μm/1708 K 厚度估计 μm/1763.25 K 厚度估计 μm/体积比最小值",[(a.D1708.abs(),1),(w.min_low_1708_um,2),(w.max_thick_edge_1708_um,2),(w.max_thick_edge_1763_um,2),(a.min_J,4)])
    budget=tab("增量 mm³/gA 积分 mm³/储热 J/净输入 J/末帧残差 %/边界差项 J/其余 J",[(a.mass_geom,5),(a.mat_vol,4),(a.Estored,4),(a.Qin-a.Qout,4),(a.Eend_pct,3),(b.Qsurface_net_J,3),(b.other_J,3)])
    performance=tab("自由度/步数/非线性重试/求解 s/物理内存 GB/任务目录 MB",[(l.dof,0),(l.last_step,0),(l.NLfail,0),(l.solver_s,0),(l.physical_GB,2),(l.disk_bytes/1e6,1)])
    rows=[]
    for desc,k,j in [('自由四面体','FS05','FS06'),('内部阻力','FS05','FS08'),('分层方式及尺寸','FS08','FS09'),('线性求解器','FS09','FS13'),('分层网格','FS13','FS11'),('时间步','FS11','FS12'),('法向细分','FS11','FS14'),('输运焓','FS14','FS15'),('面内细分','FS14','FS16')]:
        if j not in a.index or k not in a.index:continue
        r=d.loc[(d.A.isin([k,j]))&(d.B.isin([k,j]))].iloc[0]
        rows.append([desc,k+' → '+j,*[f'{v:.3f}' for v in [r.dTpeak,r.dTtrace,r.dT_at_ms,r.dUpeak,r.dUtrace,r.dDtrace_um,r.dh_um]]])
    pairs=table("单独改变项/对照/峰温差 K/峰温轨迹最大差 K/发生 ms/峰速差 mm·s⁻¹/速度轨迹最大差 mm·s⁻¹/熔深差 μm/最高表面轨迹差 μm",rows)
    return f"""
## 120 ms 全窗口结果

{fields}

表面边长取参考面以 (0.3, 0) mm 为中心、半径 1.25 mm 内边中点对应边长的中位数。首层高取顶面三角形三个顶点均在此范围内时，相邻四面体对顶点距参考顶面的中位数。液相体积为两倍半域液相率积分。表中各列分别取窗口极值，未必同时出现。

### 受控对照

{pairs}

各列为绝对差。峰温轨迹指每个输出时刻的全域最大值，速度轨迹同理。[源码与连接核查](pairs.json) 只排除指定改动段，其余源码逐字比较，另检查时间点、参考坐标、四面体连接及 MPH 中的流体离散阶次。FS05、FS08 起步有实际缩步。FS11、FS12、FS14 的主对照采用相同求解器，FS11 与 FS12 保持同一参考网格，手动步长从 1 减至 0.5 ms。两级差检验无法给出渐近收敛阶或可信 Richardson 外推。

### 固相速度

{leak}

速度单位为 mm/s。三个等温面的速度均用 P1 温度定位每条相交边的截点，对速度向量插值后取模，使用半域全部四面体。仿射场的等温切面为平面多边形，速度范数是凸函数，最大值可在顶点取到。1650 K 和 1550 K 均低于两种材料的固相线。即使固态节点 fL < 10⁻⁵ 的速度很低，跨相单元内部仍可出现显著速度。全固相邻域要求节点的全部相邻单元顶点均属固态。完全液态统计用 fL ≥ 0.99，按单帧最多计。

### 基板熔深与表面热层

{depth}

高度从原板面 z=0 向上为正。热层厚度估计为等温面与网格边交点到同一 x、y 上方自由表面的竖直距离最大值，仅为交点采样，不等同于基板熔深。体积比是每个单元当前有向体积与自身初值之比，未见单元反转不代表长宽比良好。

### 质量、能量和边界

{budget}

目标新增体积 2.40000 mm³。吸收功率相对 576 W 的最大偏差 {a.Perr_pct.max():.4f}%，最低温度 {a.Tmin.min():.5f} K。外部净输入为吸收减对流、辐射和底损，按 2 ms 输出梯形积分。新增体积已经包含在储热中，未重复扣除冷料升焓。末帧残差以累计吸收为分母。该口径为热平衡，不含动能、机械功或自由表面能。

边界差项按 ∫∫[H v_mesh·n − H_mob u·n − q_feed n_z] dA dt 估算，其中 H 为体积相对焓。三角面七点积分，网格速度由输出坐标有限差分得到，与求解器内部弱式残差有区别。再按运动学偏差、H 与 H_mob 的通量差、材料供料焓差分解，见 [interfaces.csv](interfaces.csv)。其余包含时间离散、热容和焓的插值、材料权重变化、体积分精度及未分解项，无法单独归因。未将任何诊断差值加回结果。

### 运行成本

{performance}

耗时和内存按 COMSOL 日志，磁盘含桥接任务目录中的自动保存副本。失败、关光、复开及源文件哈希单列在台账中。
"""
if __name__=='__main__':Path('tables.md').write_text(tables(),encoding='utf8')

