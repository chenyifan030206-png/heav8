"""Render stored COMSOL P1 fields only. Pure offline postprocessing, plane-tetrahedron interpolation."""
from pathlib import Path
import numpy as np,sys,csv,subprocess,os
from PIL import Image,ImageDraw,ImageFont
from matplotlib.colors import LinearSegmentedColormap
import contourpy
from functools import lru_cache
z=np.load('thermal.npz')
t=z['t']*1000;T=z['T'];xyz=z['xyz'];tet=z['tet'];pk=z['peaks']
v=xyz[tet];lo=v.min(1);hi=v.max(1)
def plane(x0,x1,y0,y1,w,h,axis,coord):
    # Rasterize directly in the original linear tetrahedra, no retriangulation.
    x=np.linspace(x0,x1,w); y=np.linspace(y1,y0,h)
    idx=np.full((h,w),-1,dtype=np.int32);weight=np.empty((h,w,4),dtype=np.float32)
    a=3-axis
    for i in np.flatnonzero((lo[:,axis]<=coord+1e-10)&(hi[:,axis]>=coord-1e-10)&(hi[:,0]>=x0)&(lo[:,0]<=x1)&(hi[:,a]>=y0)&(lo[:,a]<=y1)):
        l,r=np.searchsorted(x,[lo[i,0]-1e-9,hi[i,0]+1e-9])
        b,c=np.searchsorted(-y,[-hi[i,a]-1e-9,-lo[i,a]+1e-9])
        if b>=c or l>=r:continue
        p=v[i];mat=np.linalg.inv((p[1:]-p[0]).T)
        q=mat[:,0]*(x[l:r,None]-p[0,0])+mat[:,a]*(y[b:c,None,None]-p[0,a])+mat[:,axis]*(coord-p[0,axis])
        q=np.concatenate([1-q.sum(axis=2,keepdims=True),q],axis=2)
        keep=q.min(2)>-1e-8
        idx[b:c,l:r][keep]=i;weight[b:c,l:r][keep]=q[keep]
    assert idx.min()>=0
    return tet[idx],weight
yfix=xyz[np.unique(tet)[T[-1,np.unique(tet)].argmax()],1]
maps=[(74,219,792,660,-13.5,-9.9,-8.5,-5.5,2,0.),(954,250,594,216,-12.75,-10.55,-.8,0.,1,yfix)]
tables=[plane(x0,x1,y0,y1,w,h,ax,c) for X,Y,w,h,x0,x1,y0,y1,ax,c in maps]
# The deepest point of an affine superlevel set on each tetrahedron lies on an edge or vertex.
hot=np.max(T,axis=0)>=1708
els=tet[hot[tet].any(1)]
edges=np.unique(np.sort(els[:,np.triu_indices(4,1)].transpose(0,2,1).reshape(-1,2),axis=1),axis=0)
def depth(u):
    e=edges[(u[edges[:,0]]>=1708)!=(u[edges[:,1]]>=1708)]
    if not len(e):return None
    a,b=e.T;w=(1708-u[a])/(u[b]-u[a])
    return max(-min(xyz[a,2]*(1-w)+xyz[b,2]*w),-min(xyz[np.unique(els)[u[np.unique(els)]>=1708],2]))
ds=[depth(u) for u in T]
out=Path('media')
with (out/'steel.csv').open('w',newline='') as f:
 wr=csv.writer(f);wr.writerow('index time_ms maxSS_K x_mm y_mm z_mm depth1708_mm'.split())
 for i in range(len(t)):wr.writerow([i,t[i],pk[i],*z['peakpos'][i],ds[i]])
print('steel',yfix,ds[-1],t[np.where(pk>=1708)[0][0]],flush=True)
bg='#0c1624';fg='#f4f7fb';grey='#a9bed2';cyan='#53f9eb';amber='#ffbd71'
cmap=LinearSegmentedColormap.from_list('heat',['#162947','#24437c','#49458f','#893e82','#b9415c','#e4553b','#ff922d','#ffcd50','#fff2a2'],N=4096)
lut=(cmap(np.linspace(0,1,4096))[:,:3]*255+.5).astype('uint8')
@lru_cache(None)
def font(sz,bold=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',sz)
def label(x,y,s,sz=20,col=fg,bold=False,anchor='lm'):
 d.text((x,y),s,font=font(sz,bold),fill=col,anchor=anchor)
def line(x,y,x2,y2,color=grey,w=1):d.line((x,y,x2,y2),fill=color,width=w)
base=Image.new('RGB',(1600,1000),bg);d=ImageDraw.Draw(base)
label(48,48,'316L 基板  /  首道入口温度场',37,fg,True)
label(50,102,'COMSOL 6.3  ·  S02  /  A02 local    |    576 W 吸收功率     5 mm/s     0–60 ms',21,grey)
line(48,139,1552,139,'#31445b',2)
label(73,179,'01    基板顶面     z = 0 mm',24,fg,True)
label(865,179,'扫描方向   +x  →',19,grey,False,'rm')
label(954,179,'02    纵截面     y = %.3f mm'%yfix,24,fg,True)
label(954,219,'固定通过末帧基板最热点',18,grey)
for j,(X,Y,w,h,x0,x1,y0,y1,ax,c) in enumerate(maps):
 for val in ([-13.5,-13,-12.5,-12,-11.5,-11,-10.5,-10] if not j else [-12.6,-12.2,-11.8,-11.4,-11,-10.6]):
    xp=X+(val-x0)/(x1-x0)*(w-1);line(xp,Y+h,xp,Y+h+6);label(xp,Y+h+23,'%g'%val,16,grey,False,'mm')
 for val in ([-8.5,-8,-7.5,-7,-6.5,-6,-5.5] if not j else [-.8,-.6,-.4,-.2,0]):
    yp=Y+(y1-val)/(y1-y0)*(h-1);label(X-10,yp,'%g'%val,16,grey,False,'rm')
 label(X+w+5,Y+h+23,'x',17,grey)
 label(X-44,Y-13,'z' if j else 'y',18,grey)
label(954,544,'03    基板瞬时最高温度',23,fg,True)
label(1548,544,'K',20,grey,False,'rm')
gx=lambda val:1008+val*9
gy=lambda val:795-(val-250)*.125
for k in [300,800,1300,1708]:
 y=gy(k);label(995,y,str(k),17,cyan if k==1708 else grey,False,'rm');line(1008,y,1548,y,cyan if k==1708 else '#324157')
for ms in range(0,61,10):
 label(gx(ms),814,str(ms),16,grey,False,'mm')
label(1548,841,'时间  /  ms',16,grey,False,'rm')
label(954,875,'1708 K 等温线',19,cyan,True);label(1110,875,'316L 液相线判据',18,grey)
label(1548,875,'空间坐标单位  mm',17,grey,False,'rm')
bar=np.tile(lut[np.linspace(0,4095,792).astype(int)][None,:,:],(13,1,1))
base.paste(Image.fromarray(bar),(74,936))
for k in [293.15,600,900,1200,1500,1708,1850]:
 label(74+791*(k-293.15)/1556.85,970,'%g'%k,16,grey,False,'mm')
label(893,942,'K',18)
label(954,940,'历史解离线重绘  ·  HOLD / SCREEN_ONLY',19,grey,True)
label(954,972,'只显示基板，未显示虚拟沉积域。非实测熔合线。',17,grey)
def frame(i):
 global d
 im=base.copy();d=ImageDraw.Draw(im)
 label(950,34,'求解时刻',18,grey);label(950,85,f'{t[i]:.3f} ms',30,fg,True)
 label(1170,34,'基板峰温',18,grey);label(1170,85,f'{pk[i]:.1f} K',30,amber,True)
 label(1378,34,'液相线最大深度',18,grey)
 label(1378,85,'未达到' if ds[i] is None else f'{ds[i]*1e3:.1f} μm',26,cyan,True)
 for (X,Y,w,h,x0,x1,y0,y1,ax,c),(nodes,weights) in zip(maps,tables):
    img=np.einsum('ijk,ijk->ij',T[i,nodes],weights)
    assert img.min()>293.14 and img.max()<1850
    pix=lut[np.rint((img-293.15)*4095/1556.85).astype(int)]
    im.paste(Image.fromarray(pix),(X,Y))
    if img.max()>=1708:
        for p in contourpy.contour_generator(z=img).lines(1708):
            if len(p)>1:d.line([tuple(v) for v in (p+[X,Y])],fill=cyan,width=3,joint='curve')
    if ax==2:
        yy=Y+(y1-yfix)/(y1-y0)*(h-1)
        for u in range(X,X+w-6,14):line(u,yy,u+5,yy,'#f0f3fb',1)
        cx=X+(-12+.005*t[i]-x0)*(w-1)/(x1-x0);cy=Y+(y1+7)*(h-1)/(y1-y0)
        d.ellipse((cx-6,cy-6,cx+6,cy+6),outline=fg,width=2)
        label(X+18,Y+26,'○  光束中心      ┄  纵截面位置',17)
        if ds[i] is not None:label(X+18,Y+h-28,'青色轮廓内  T ≥ 1708 K',18,cyan,True)
 pts=list(zip(gx(t[:i+1]),gy(pk[:i+1])))
 if i:d.line(pts,fill=amber,width=4)
 xx,yy=pts[-1];d.ellipse((xx-5,yy-5,xx+5,yy+5),fill=fg)
 return im
indices=sorted(set([int(np.argmin(abs(t-k))) for k in [10,25,35,40,45,50,55,60]]+[int(np.where(pk>=1708)[0][0])]))
def name(i):return out/('steel_%06dus.png'%round(t[i]*1000))
for i in indices:frame(i).save(name(i))
if '--video' in sys.argv:
 exe=os.environ['FFMPEG']
 proc=subprocess.Popen([exe,'-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1600x1000','-r','30','-i','-','-an','-c:v','libx264','-threads','5','-preset','fast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'A02_steel.mp4')],stdin=subprocess.PIPE)
 ids=np.argmin(abs(t[:,None]-np.linspace(0,60,601)),axis=0)
 last=-1
 with (out/'frames.csv').open('w',newline='') as f:
    wr=csv.writer(f);wr.writerow(['frame','solution_index','time_ms'])
    for j,i in enumerate(ids):
        if last!=i:buf=frame(i).tobytes();last=i
        proc.stdin.write(buf);wr.writerow([j,i,t[i]])
 proc.stdin.close()
 assert proc.wait()==0
 print('encoded',len(ids),'frames from',len(set(ids)),'distinct times')

