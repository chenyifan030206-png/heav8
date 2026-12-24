"""Optional matplotlib replay of the supplied benchmark."""
import csv,matplotlib.pyplot as plt
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'evidence'
a={r['run']:r for r in csv.DictReader((P/'summary.csv').open())}
fig,ax=plt.subplots(1,3,figsize=(13.3,4.7))
fig.subplots_adjust(left=.068,right=.976,wspace=.36,top=.73,bottom=.22)
blue,green,red,ink='#23658d','#007662','#ae492e','#193453'
fig.text(.05,.9,'Which thermal outputs survive coarsening?',fontsize=19,weight='bold',color=ink)
fig.text(.05,.82,'Independent finite-volume tests    /    A alloy on 316L    /    all temperatures in kelvin',color='#546880',fontsize=11)
for j,title in enumerate(['Single-track steel peak','Single-track depth proxy','Pre-layer rise proxies']):
 p=ax[j];p.set_title(title,loc='left',fontsize=12,pad=10,weight='bold',color=ink)
 p.spines[['top','right','left']].set_visible(False);p.spines['bottom'].set_color('#afbdcb')
 p.grid(axis='y',color='#dae1e9');p.set_axisbelow(True);p.tick_params(length=0,pad=7,colors=ink)
 p.set_xlabel('Core cell width (mm)',labelpad=9,color=ink)
 p.set_xlim(1.07,.18 if j<2 else .41)
 ids=['fixed'+str(n) for n in [2,3,4,6,8]] if j<2 else ['time2','time3','full4']
 xs=[float(a[i]['h_mm']) for i in ids];p.set_xticks(xs,[f'{x:.2f}' for x in xs],fontsize=9)
 def y(k):return [float(a[i][k] or 'nan') for i in ids]
 if j==0:
  p.plot(xs,y('peakSS_K'),'-o',color=blue);p.axhline(1708,color=red,ls='--',lw=1.2)
  p.text(.69,1740,'1708 K',color=red);p.set_ylim(1600,2300)
 elif j==1:
  p.plot(xs,y('d1708_proxy_max_mm'),'-o',color=green);p.set_ylim(.43,.59)
  p.text(1.,.455,'No crossing\nat 1 mm',color=red,fontsize=9)
 else:
  for k,c,name in [('rise2_proxy_K',blue,'Layer 2'),('rise3_proxy_K',green,'Layer 3')]:
   p.plot(xs,y(k),'-o',color=c);p.text(.88,y(k)[0]+4,name,color=c)
  p.set_ylim(100,180)
fig.text(.05,.034,'Left and center: 4.8 s, fixed 0.625 ms step.     Right: build 01, 255.2 s, identical 99,528 steps.     Screening only, no COMSOL calibration.',fontsize=9,color='#546880')
fig.savefig(P/'sensitivity.png',dpi=155)
