from basis import evaluate,phase,support
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageColor
import numpy as np,pandas as pd,sys,subprocess,os,math,csv
import matplotlib.tri as tri
from functools import lru_cache
import contourpy
a,b=sys.argv[1:3];data=np.load(a+'.npz');U=data['U'];t=data['t'];tet=data['tet']
q=pd.read_csv(a+'_checks.csv')
on,off=[pd.read_csv(c+'.csv') for c in (a,b)]
assert np.allclose(on.s,off.s) and np.allclose(on.s,t)
def surface(axis,value=0):
    f=tet[(np.abs(U[axis,0,tet]-value)<1.e-7).sum(1)==3]
    f=f[(np.abs(U[axis,0,f]-value)<1.e-7)].reshape(-1,3)
    return f
top=surface(12);section=surface(11);side=surface(10,5.)
def interpolate2(x,y,f,X,Y,vals):
    nodes,I=np.unique(f,return_inverse=True);I=I.reshape(-1,3)
    xx=x[nodes];yy=y[nodes];l,m,n=I.T
    neg=(xx[m]-xx[l])*(yy[n]-yy[l])<(xx[n]-xx[l])*(yy[m]-yy[l])
    I[neg]=I[neg][:,[0,2,1]]
    grid=tri.Triangulation(xx,yy,I)
    return [tri.LinearTriInterpolator(grid,z[nodes])(X,Y).filled(np.nan) for z in vals]
def cmap(stops):
    c=np.array([ImageColor.getrgb(k) for k in stops])
    return np.rint([np.interp(np.linspace(0,1,4096),np.linspace(0,1,len(c)),v) for v in c.T]).astype('uint8').T
hot=cmap(['#1b3151','#304f9a','#703d99','#bc365f','#f46536','#ffb22b','#fffab3'])
cool=cmap(['#132039','#204e85','#117c98','#08bdad','#76edbd','#fbf98e'])
bg='#0a1424';fg='#f3f7fd';dim='#a5bbcd';edge='#2e445c';gold='#ffbc57';cy='#58eacc';pale='#bdc7e2'
@lru_cache(None)
def font(n,b):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
def label(x,y,s,n=21,c=fg,b=False,an='lm'):d.text((x,y),s,font=font(n,b),fill=c,anchor=an)
def line(v,col=dim,w=2):d.line([tuple(k) for k in np.rint(v).astype(int)],fill=col,width=w,joint='curve')
def bar(x,y,w,lut,minimum,maximum,unit):
    im.paste(Image.fromarray(np.tile(lut[np.linspace(0,4095,w).astype(int)],(13,1,1))),(x,y))
    for r in [0,.25,.5,.75,1.]:
        label(x+r*w,y+33,f'{minimum+r*(maximum-minimum):.0f}',17,dim,False,'mm')
    label(x+w+26,y+8,unit,20,fg,True)
def arrow(x,y,dx,dy,c):
    norm=np.hypot(dx,dy)
    if norm<2:return
    v=np.array([dx,dy]);P=np.array([x,y]);q=P+v;r=min(norm*.48,8)/norm
    w=np.array([-dy,dx])*.48
    line([P,q],c,2);line([q-(v+w)*r,q,q-(v-w)*r],c,2)
def drawChart(x0,x1,y0,y1,vmax,col,variable,nm,fac):
    label(x0,y0-36,nm,22,fg,True)
    vals=[]
    for df in [on,off]:vals.append(df[variable].values*fac)
    for r in [0,.5,1]:
        y=y1-(y1-y0)*r;line([[x0,y],[x1,y]],edge,1)
        label(x0-12,y,f'{r*vmax:.0f}',17,dim,False,'rm')
    X=x0+t/t[-1]*(x1-x0)
    for val,c,w in [(vals[1],pale,5),(vals[0],col,3)]:
        Y=y1-(y1-y0)*val/vmax
        if i:line(np.stack([X[:i+1],Y[:i+1]],1),c,w)
        d.ellipse((X[i]-4,Y[i]-4,X[i]+4,Y[i]+4),fill=c)
    label(x0,y1+23,'0',17,dim);label(x1,y1+23,f'{t[-1]*1e3:.0f} ms',17,dim,False,'rm')
    label(x1,y0-36,f'{vals[0][i]:.2f}  /  {vals[1][i]:.2f}',20,col,True,'rm')
# Orthographic projection looking from the front, half-domain at y>=0.
def proj(x,y,z):
    scale,cx,cy=(78,492,456) if globalview else (154,473,511)
    return cx+scale*(.932*x+.362*y),cy+scale*(.362*.48*x-.932*.48*y-.877*z)
GX,GY=np.meshgrid(np.arange(1080),np.arange(490))
X,Y=np.meshgrid(np.linspace(-1.8,2.7,630),np.linspace(1.65,-1.65,462))
tlim=100*math.ceil(max(on.Tmax_K.max(),off.Tmax_K.max())/100)
def velmap(i):
    x,y,z,T,u,v,w,fl,A,p,xx,yy,zz=U[:13,i];s=t[i]
    ax,ay,az,tx,ty,tz,tt,ta=interpolate2(x,y,top,X,np.abs(Y),[*U[13:16,i],xx,yy,z,T,A])
    ff=phase(a,tx,ty,tz,tt,s,ta)
    uu,vv,ww=.1*support(a,tx,ty,tz,tt,s,ta)*np.stack([ax,ay,az])
    vv*=np.sign(Y);sp=1000*np.sqrt(uu**2+vv**2+ww**2)
    return uu,vv,ww,ff,sp
surfmax=np.array([velmap(i)[-1].max() for i in range(len(t))])
qmax=pd.read_csv(a+'_inside.csv').sample_mm_s.values
pd.DataFrame(dict(s=t,surface_sample_mm_s=surfmax,volume_sample_mm_s=qmax,comsol_mm_s=on.Umax_ms*1000)).to_csv(a+'_speed.csv',index=False)
ulim=max(4,4*math.ceil(max(surfmax.max(),qmax.max())/4),4*math.ceil(1000*max(on.Umax_ms.max(),off.Umax_ms.max())/4))
def make(j,wide=False):
    global d,im,i,globalview
    globalview=wide
    i=j;x,y,z,T,u,v,w,fl,A,p,xx,yy,zz=U[:13,i];s=t[i]
    im=Image.new('RGB',(1920,1080),bg);d=ImageDraw.Draw(im)
    label(55,53,'VC-4  /  316L     单道熔覆热流耦合',36,fg,True)
    label(57,108,'COMSOL 6.3   ·   自由表面   /   液侧独立自由度   /   相变   /   马兰戈尼效应      HOLD   ·   未通过收敛验证',21,dim)
    for px,k,val,c in [(1035,'求解时刻',f'{s*1000:.1f} ms',fg),(1315,'最高温度',f'{T.max():.1f} K',gold),(1598,'场峰速',f'{on.Umax_ms[i]*1000:.2f} mm/s',cy)]:
        label(px,42,k,20,dim);label(px,94,val,31,c,True)
    line([[52,145],[1868,145]],edge)
    label(55,185,('01     温度场   /   沿扫描线剖切' if wide else '02     熔池局部   /   沿扫描线剖切'),25,fg,True)
    label(55,224,'白线为自由表面    ·    虚线为原始基板高度',19,dim)
    label(1106,188,f'{a}   /   1708 K 基板熔深  {abs(q.z1708_depth_um[i]):.1f} μm',20,gold,True,'rm')
    label(1106,224,f'原基板范围最高温度  {q.max_T_z_le_0[i]:.1f} K',18,dim,False,'rm')
    label(1204,185,'表面流场   /   速度大小与面内方向',25,fg,True)
    label(1834,185,'y (mm)',17,dim,False,'rm')
    # Draw directly from tetrahedron boundary triangles
    sx,sy=proj(x,y,z)
    arr=np.zeros((*GX.shape,3),np.uint8);arr[:]=ImageColor.getrgb(bg)
    for f in ((section,side,top) if wide else (section,top)):
        zimg,=interpolate2(sx,sy,f,GX+52,GY+258,[T]);ok=np.isfinite(zimg)
        assert np.min(zimg[ok])>0 and np.max(zimg[ok])<=tlim+1e-4
        arr[ok]=hot[np.rint(zimg[ok]*4095/tlim).astype(int)]
    im.paste(Image.fromarray(arr),(52,258))
    idx=np.flatnonzero((abs(yy)<1e-8)&(abs(zz)<1e-8));idx=idx[x[idx].argsort()]
    Xl=np.linspace(-4 if wide else -2.9,5 if wide else 4.5,401);pts=np.stack(proj(Xl,0,np.interp(Xl,x[idx],z[idx])),1)
    line(pts[(pts[:,0]>53)&(pts[:,0]<1131)],fg,2)
    if wide:
        for points in [[(-4,0,0),(-4,0,-3),(5,0,-3),(5,4,-3),(5,4,0),(-4,4,0),(-4,0,0)],[(5,0,-3),(5,0,0),(5,4,0)]]:
            line([proj(*pt) for pt in points],'#789abb',1)
        label(304,548,'316L 基板',22,fg,True)
        label(304,583,'9 × 4 × 3 mm  /  半模型',18,pale)
        line([proj(0,0,np.interp(0,x[idx],z[idx])),(377,353),(216,353)],fg,2)
        label(210,351,'沉积表面',21,fg,True,'rm')
    for r in np.arange(-4 if wide else -2.9,5 if wide else 4.48,.125):line([proj(r,0,0),proj(r+.065,0,0)],pale,1)
    if not wide:
        label(83,672,'316L',24,fg,True)
        label(85,708,'y = 0 mm',19,pale)
        line([[367,697],[521,697]],fg,3)
        label(444,720,'1 mm',17,fg,False,'mm')
    label(825,290,'扫描方向  +x',20,fg,True)
    arrow(826,314,141,26,fg)
    label(884 if wide else 830,705,f'最大增高   {on.h_mm[i]:.3f} mm',21,fg,True)
    bar(72,766,966,hot,0,tlim,'K')
    uu,vv,ww,ff,sp=velmap(i)
    assert np.isfinite(sp).all() and sp.max()<ulim+.0001
    im.paste(Image.fromarray(cool[np.rint(sp*4095/ulim).astype(int)]),(1204,236))
    for k in contourpy.contour_generator(z=ff).lines(.5):
        if len(k)>1:line(k+[1204,236],gold,2)
    for row in range(26,446,41):
        for col in range(25,612,41):
            if ff[row,col]>.01:arrow(1204+col,236+row,uu[row,col]*34000/ulim,-vv[row,col]*34000/ulim,fg)
    cx=1204+629*(5*s+1.8)/4.5
    d.ellipse((cx-7,460,cx+7,474),outline=fg,width=2)
    for k in [-1,0,1]:
        label(1192,467-140*k,str(k),17,dim,False,'rm')
    for k in [-1,0,1]:
        label(1204+629*(k+1.8)/4.5,717,str(k),17,dim,False,'mm')
    label(1829,718,'x  (mm)',18,dim,False,'rm')
    label(1204,746,'金线  fL = 0.5    /    圆圈  光心    /    y 方向镜像',18,dim)
    bar(1210,768,558,cool,0,ulim,'mm/s')
    line([[52,829],[1868,829]],edge)
    drawChart(120,872,896,1024,tlim,gold,'Tmax_K','峰温  (K)      '+a+'  /  '+b,1)
    drawChart(1080,1856,896,1024,ulim,cy,'Umax_ms','场峰速  (mm/s)      '+a+'  /  '+b,1000)
    return im
if __name__=='__main__':
 for ms in [0,40,60,80,100,120]:
    if ms<=1000*t[-1]+1.e-4:make(np.argmin(abs(t*1000-ms))).save(f'{a}_{ms:03.0f}ms.png')
 make(len(t)-1,True).save(a+'_overview.png')
 if '--video' in sys.argv:
    proc=subprocess.Popen([os.environ['FFMPEG'],'-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','30','-i','-','-an','-c:v','libx264','-threads','6','-preset','fast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',a+'_'+b+'.mp4'],stdin=subprocess.PIPE)
    with open(a+'_'+b+'_frames.csv','w',newline='') as fp:
        wr=csv.writer(fp);wr.writerow(['frame','index','s','view']);frame=0
        for wide,j in [(w,k) for w in (True,False) for k in range(len(t))]:
            buf=make(j,wide).tobytes()
            for _ in range(6 if j+1<len(t) else 45):
                wr.writerow([frame,j,t[j],'overview' if wide else 'detail']);proc.stdin.write(buf);frame+=1
    proc.stdin.close();assert proc.wait()==0;print('video frames',frame)

