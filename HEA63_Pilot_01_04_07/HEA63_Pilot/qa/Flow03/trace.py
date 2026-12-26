"""P1 isosurface reconstruction. Each triangle is cut from one exported tetrahedron."""
import numpy as np,pandas as pd,sys,subprocess,os,csv
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
def extract(name):
    obj=np.load(name+'.npz');U=obj['U'];tet=obj['tet'];times=obj['t']
    r=pd.read_csv(name+'_interface.csv');meta=[];bag={}
    for k,t in enumerate(times):
        x,y,z,T,u,v,w=U[:7,k]
        p=np.c_[x,y,z,1000*u,1000*v,1000*w]
        for level in (1650,1675):
            d=T-level
            count=(d[tet]<0).sum(1);tris=[]
            for n in (1,2,3):
                ft=tet[count==n]
                if not len(ft):continue
                idx=np.take_along_axis(ft,np.argsort(d[ft],axis=1),axis=1)
                if n==3:idx=idx[:,::-1]
                def edge(i,j):
                    a,b=idx[:,i],idx[:,j];frac=-d[a]/(d[b]-d[a])
                    return p[a]+frac[:,None]*(p[b]-p[a])
                if n==2:
                    ac,bc,bd,ad=edge(0,2),edge(1,2),edge(1,3),edge(0,3)
                    tris.extend([np.stack((ac,bc,bd),axis=1),np.stack((ac,bd,ad),axis=1)])
                else:tris.append(np.stack((edge(0,1),edge(0,2),edge(0,3)),axis=1))
            m=np.concatenate(tris) if tris else np.empty((0,3,6))
            peak=np.linalg.norm(m[:,:,3:],axis=2).max(initial=0)
            assert abs(peak-(r.v1650 if level==1650 else r.solidus_mm_s)[k])<1e-6
            if len(m):
                dv=m[:,1:,:3]-m[:,:1,:3]
                area=np.linalg.norm(np.cross(dv[:,0],dv[:,1]),axis=1)/2
                vv=m[:,:,3:]
                e=((vv.sum(1)**2).sum(1)+(vv**2).sum((1,2)))/12
                rms=np.sqrt((area*e).sum()/area.sum())
            else:area=np.zeros(0);rms=np.nan
            meta.append(dict(s=t,T=level,triangles_half=len(m),area_mm2=area.sum()*2,rms_mm_s=rms,peak_mm_s=peak))
            bag[f'T{level}_{k}']=m
    pd.DataFrame(meta).to_csv(name+'_surfaces.csv',index=False)
    np.savez_compressed(name+'_surfaces.npz',**bag)
    return bag
bg='#0b1727';fg='#f9fcff';dim='#a6bdd1';line='#354762';yellow='#ffbd63';green='#73eed3'
@lru_cache(None)
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
def paint(d,x,y,txt,n=24,col=fg,b=False,anchor='lm'):
    d.text((x,y),txt,font=font(n,b),fill=col,anchor=anchor)
def plot(name,m,s,lim):
    mat=np.zeros((382,824,3),dtype=np.uint8);mat[:]=(16,35,56);pix=np.full((382,824),-999.)
    if not len(m):return Image.fromarray(mat)
    P=m.copy();P[:,:,0]=200*(P[:,:,0]+1.8);P[:,:,1]=352-200*P[:,:,1]
    for f in P:
        a=f[0];B=f[1:]-a;inv=np.linalg.det(B[:,:2])
        if abs(inv)<1.e-8:continue
        l,b=np.maximum(np.floor(f[:,:2].min(0)).astype(int),0)
        h,c=np.minimum(np.ceil(f[:,:2].max(0)).astype(int)+1,[824,382])
        if l>=h or b>=c:continue
        yy,xx=np.mgrid[b:c,l:h];x=xx-a[0];y=yy-a[1]
        r=(x*B[1,1]-y*B[1,0])/inv;q=(B[0,0]*y-B[0,1]*x)/inv
        z=a[2]+r*B[0,2]+q*B[1,2]
        inside=(r>=0)&(q>=0)&(r+q<=1)&(z>=pix[b:c,l:h])
        ux=a[3:]+r[inside,None]*B[0,3:]+q[inside,None]*B[1,3:]
        mag=np.linalg.norm(ux,axis=1)
        assert mag.max(initial=0)<=lim+.0001
        mat[b:c,l:h][inside]=palette[np.rint(np.sqrt(mag/lim)*4095).astype(int)]
        pix[b:c,l:h][inside]=z[inside]
    im=Image.fromarray(mat);d=ImageDraw.Draw(im,'RGBA')
    for f in P:
        pt=[tuple(p) for p in f[:,:2]]
        d.line(pt+[pt[0]],fill=(178,211,235,70),width=1)
    a=P.reshape(-1,6);x,y=a[np.linalg.norm(a[:,3:],axis=1).argmax(),:2]
    d.ellipse((x-9,y-9,x+9,y+9),outline='white',width=3)
    return im
stops=np.array([[23,55,88],[28,111,148],[10,174,165],[165,220,123],[254,217,79],[255,127,62]])
palette=np.rint([np.interp(np.linspace(0,5,4096),np.arange(6),v) for v in stops.T]).T.astype('uint8')
def video(names):
    a,b=names
    t=np.load(a+'.npz')['t'];surfs=[extract(n) for n in names]
    traces=[pd.read_csv(n+'_interface.csv') for n in names]
    vmax=np.ceil(max(r.v1650.max() for r in traces)/10)*10
    vf=np.ceil(max(r.solidus_mm_s.max() for r in traces)/10)*10
    stem='trace_'+a+'_'+b
    proc=subprocess.Popen([os.environ['FFMPEG'],'-n','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','30','-i','-','-an','-c:v','libx264','-threads','5','-preset','fast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',stem+'.mp4'],stdin=subprocess.PIPE)
    frames=[]
    for k,s in enumerate(t):
        im=Image.new('RGB',(1920,1080),bg);d=ImageDraw.Draw(im)
        paint(d,70,57,'固相速度泄漏   /   1650 K 等温面',40,fg,True)
        paint(d,70,117,'VC-4  /  316L     ·     COMSOL 6.3     ·     沿 −z 方向俯视半域     ·     白圈标出速度峰值位置',22,dim)
        paint(d,1846,60,f'{s*1000:5.1f} ms',38,yellow,True,'rm')
        paint(d,1846,114,'HOLD     /     数值诊断',22,dim,False,'rm')
        for i,n in enumerate(names):
            x=84+950*i;m=surfs[i]['T1650_'+str(k)]
            paint(d,x,186,n+('    全焓基准' if n=='FS15' else '    跨相切分'),27,[yellow,green][i],True)
            paint(d,x+820,186,(f'峰值   {traces[i].v1650[k]:.2f} mm/s' if len(m) else '尚无交点'),24,fg,True,'rm')
            im.paste(plot(n,m,s,vmax),(x,219))
            if not len(m):paint(d,x+412,405,'尚未形成 1650 K 等温面',24,dim,False,'mm')
            for z in (0,.5,1,1.5):paint(d,x-13,571-z*200,str(z),18,dim,False,'rm')
            for v in (-1,0,1):paint(d,x+360+200*v,619,str(v),18,dim,False,'mm')
            paint(d,x+824,619,'x (mm)',18,dim,False,'rm');paint(d,x,242,'  y (mm)',18,dim)
        paint(d,85,665,'平方根色标',20,dim);im.paste(Image.fromarray(np.tile(palette[np.linspace(0,4095,1250).astype(int)],(14,1,1))),(322,656))
        for v in np.linspace(0,1,6):paint(d,322+v*1250,692,f'{v*v*vmax:.1f}',18,dim,False,'mm')
        paint(d,1605,664,'mm/s',20)
        for i,(field,limit) in enumerate([('v1650',vmax),('solidus_mm_s',vf)]):
            x=85+950*i
            paint(d,x,755,('1650 K 固相' if i==0 else '1675 K 切分面')+'   /   速度峰值  (mm/s)',24,fg,True)
            for f in (0,.5,1):
                yy=965-162*f;d.line((x,yy,x+824,yy),fill=line,width=1)
                paint(d,x-12,yy,f'{limit*f:.0f}',18,dim,False,'rm')
            for r,c in zip(traces,(yellow,green)):
                pts=[(x+824*t[j]/t[-1],965-162*r[field][j]/limit) for j in range(k+1) if r[field][j]>0]
                if len(pts)>1:d.line(pts,fill=c,width=4)
            paint(d,x,990,'0',18,dim);paint(d,x+824,990,'120 ms',18,dim,False,'rm')
        paint(d,85,1040,'三角面由四面体切分得到，颜色表示速度矢量的模。无交点时曲线留空。',20,dim)
        paint(d,1490,1040,'━  '+a,22,yellow,True);paint(d,1690,1040,'━  '+b,22,green,True)
        if k in [40,47,60]:im.save(stem+f'_{k*2}ms.png')
        raw=im.tobytes()
        for _ in range(9 if k!=60 else 60):
            proc.stdin.write(raw);frames.append((len(frames),k,s))
    proc.stdin.close();assert proc.wait()==0
    pd.DataFrame(frames,columns=['frame','index','s']).to_csv(stem+'_frames.csv',index=False)
    print(stem,len(frames))
if __name__=='__main__':
    if sys.argv[1]=='video':video(sys.argv[2:4])
    else:
        for n in sys.argv[1:]:extract(n)

