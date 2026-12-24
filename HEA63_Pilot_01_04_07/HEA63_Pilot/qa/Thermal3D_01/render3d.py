"""Rasterize the original P1 tetrahedra by orthographic ray/plane intersection."""
from field import *
from PIL import Image,ImageDraw,ImageFont,ImageColor
from functools import lru_cache
import os,subprocess,math
from scipy.optimize import brentq
D=pd.read_csv('R02_A02_local.csv')
v=xyz[tet];lo=v.min(1);hi=v.max(1)
bg='#0b1523';fg='#f1f6fc';grey='#acc2d7';cyan='#58f4ea';gold='#ffc362';linecol='#2b4259'
@lru_cache(None)
def font(size,bold):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size)
def label(x,y,s,n=22,color=fg,b=False,a='lm'):
    draw.text((x,y),s,font=font(n,b),anchor=a,fill=color)
def path(pts,c=grey,w=2):
    draw.line([tuple(map(round,p)) for p in pts],fill=c,width=w,joint='curve')
def line(x,y,u,v,c=grey,w=2):path([(x,y),(u,v)],c,w)
def dots(x,y,u,v,c):
    for r in np.arange(0,1,.04):line(x+(u-x)*r,y+(v-y)*r,x+(u-x)*(r+.02),y+(v-y)*(r+.02),c,2)
# Calibrated thermal palette, K. Full range includes all raw values.
K=[293.15,500,850,1150,1400,1600,1708,1850,2500]
colors=['#192f54','#324a96','#733e94','#bf3969','#f06736','#ffa52a','#ffd552','#fff4ac','#ffffff']
C=np.array([ImageColor.getrgb(c) for c in colors])
lut=np.rint(np.array([np.interp(np.arange(25002)*.1,K,col) for col in C.T]).T).astype('uint8')
assert T.min()>293.14 and T.max()<2500
# Camera is on the -x, -y, +z side. Each face samples T in physical coordinates.
ca,sa=np.cos(.59),np.sin(.59);el=.592
M=158*np.array([[ca,-sa,0],[-sa*np.sin(el),-ca*np.sin(el),-np.cos(el)]])
def project(p):return (np.asarray(p)+[12,7,0])@M.T+[579,596]
def plan(p):return (np.asarray(p)+[12,7,0])@np.diag([200,-200,0])[:,:2]+[1525,408]
def face(proj,axis,value,ranges,isA):
    other=[k for k in range(3) if k!=axis]
    o=np.zeros(3);o[axis]=value
    P=proj(o);m=(proj(o+np.eye(3)[other])-P).T
    corners=P+np.array([[a,b] for a in ranges[0] for b in ranges[1]])@m.T
    l,b=np.floor(corners.min(0)).astype(int);r,h=np.ceil(corners.max(0)).astype(int)
    assert 0<=l<r<1920 and 0<=b<h<1080
    X,Y=np.meshgrid(np.arange(l,r+1),np.arange(b,h+1))
    uv=(np.stack([X-P[0],Y-P[1]],2)@np.linalg.inv(m).T)
    valid=np.all((uv>=np.array(ranges)[:,0]-1e-8)&(uv<=np.array(ranges)[:,1]+1e-8),2)
    idx=np.full(X.shape,-1,dtype=np.int32);W=np.empty((*X.shape,4),np.float32)
    dom=aa if isA else ss
    ok=(lo[:,axis]<=value+1.e-9)&(hi[:,axis]>=value-1.e-9)
    for k,(left,right) in zip(other,ranges):ok&=(lo[:,k]<=right+1e-9)&(hi[:,k]>=left-1e-9)
    for i in dom[ok[dom]]:
        pts=v[i];px=P+pts[:,other]@m.T
        x0,y0=np.maximum(0,np.floor(px.min(0)-[l,b]).astype(int))
        x1,y1=np.minimum([r-l+1,h-b+1],np.ceil(px.max(0)-[l,b]).astype(int)+1)
        if x1<=x0 or y1<=y0:continue
        sl=np.s_[y0:y1,x0:x1]
        mat=np.linalg.inv(pts[1:]-pts[0])
        q=uv[sl]@mat[other]+(o-pts[0])@mat
        q=np.concatenate([1-q.sum(2,keepdims=True),q],axis=2)
        good=(q.min(2)>-1e-7)&valid[sl]
        idx[sl][good]=i;W[sl][good]=q[good]
    assert np.all(idx[valid]>=0),(axis,value,np.sum(idx[valid]<0))
    xx=uv[valid][:,0] if axis else np.full(valid.sum(),value)
    nodes=tet[idx[valid]];weights=W[valid]
    assert abs(np.einsum('ij,ij->i',xyz[nodes,0],weights)-xx).max()<2.e-6
    return Y[valid],X[valid],nodes,weights,xx,isA
def rect(axis,value,r1,r2,A=False):return face(project,axis,value,[r1,r2],A)
top=face(plan,2,0,[[-13.5,-10.5],[-8,-6]],False)
xr=(-14.3,-9.7);zr=(-.82,0);xa=(-12,-11.49);za=(0,2)
def build(cut):
    yr=(-7 if cut else -9,-5);ya=(-7 if cut else -8,-6)
    return [top,rect(0,-14.3,yr,zr),rect(1,yr[0],xr,zr),rect(2,0,xr,yr),rect(0,-12,ya,za,True),rect(1,ya[0],xa,za,True),rect(2,2,xa,ya,True)]
def cont(u,L,pr):
    q=u[f];ids=f[(q.max(1)>=L)&(q.min(1)<L)]
    for a in ids:
        pts=[]
        for k,l in zip(a,np.roll(a,1)):
            if (u[k]>=L)!=(u[l]>=L):pts.append(pr(xyz[k]+(xyz[l]-xyz[k])*(L-u[k])/(u[l]-u[k])))
        if len(pts)==2:path(pts,cyan,3)
def box(x,y,z,color):
    x0,x1=x;y0,y1=y;z0,z1=z
    path(project([[x0,y1,z0],[x0,y0,z0],[x1,y0,z0],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1],[x0,y1,z0]]),color,2)
    for pt in [[x0,y1,z1],[x1,y0,z1],[x0,y0,z0]]:path(project([[x0,y0,z1],pt]),color,2)
Z=np.linspace(-13.5,-10.5,601)
def frame(i,cut,maps):
    global draw
    s=t[i];u=T[i];h=hist.iloc[i];a=D.iloc[i]
    pix=np.empty((1080,1920,3),np.uint8);pix[:]=ImageColor.getrgb(bg)
    maskA=np.zeros((1080,1920),np.uint8)
    for Y,X,nodes,weights,xx,isA in maps:
        if isA and g(-12,s)<=.01:continue
        heat=np.einsum('ij,ij->i',u[nodes],weights)
        rgb=lut[np.rint(10*heat).astype(np.int32)]
        if isA:
            good=g(xx,s)>.01
            pix[Y[good],X[good]]=rgb[good];maskA[Y[good],X[good]]=255
        else:pix[Y,X]=rgb
    im=Image.fromarray(pix);draw=ImageDraw.Draw(im)
    label(52,50,'首道入口温度场',38,fg,True)
    label(54,103,'COMSOL 6.3   /   S02   ·   A02 local     |     已存解离线重建     |     HOLD',21,grey)
    for x,txt,val,c in [(950,'求解时刻',f'{1000*s:06.3f} ms',cyan),(1265,'316L 基板峰温',f'{h.MaxdomSS:.1f} K',gold),(1580,'A 域筛选峰温',f'{h.MaxdomA:.1f} K',fg)]:
        label(x,39,txt,21,grey);label(x,90,val,34,c,True)
    line(52,142,1868,142,linecol,2);line(1134,172,1134,993,linecol,2)
    label(52,187,'02    中心剖切   /   y = −7 mm' if cut else '01    三维外表面   /   起扫局部',28,fg,True)
    label(54,232,'显示首层 g > 0.01 的区域，轮廓表示激活范围' if not cut else '保留 y ≥ −7 mm 的半侧，显示层内与基板内部温度',21,grey)
    yr=(-7 if cut else -9,-5);ya=(-7 if cut else -8,-6)
    box(xr,yr,zr,'#7694b4')
    if g(-12,s)>.01:
        im.paste(Image.fromarray(pix),(0,0),Image.fromarray(maskA))
        front=brentq(lambda x:g(x,s)-.01,-12,-11.49)
        box((-12,front),ya,za,'#e5f0fc')
        p=project([-12,-6,1.65]);path([p,p+[-63,-33],[279,p[1]-33]],fg,2)
        label(54,p[1]-34,'首层 A  ·  2 mm',24,fg,True)
    else:label(54,342,'首层尚未达到显示阈值',22,grey)
    p=project([-14.3,-5.65,-.41])
    path([p,[83,p[1]+96],[83,856]],grey,2)
    label(53,883,'316L 基板',26,fg,True)
    label(53,924,'截取表层 0.82 mm',20,grey)
    if cut:
        label(345,862,'首层激活体积',20,grey)
        label(345,912,f'{h.active:.3f} mm³',26,fg,True)
        label(597,862,'冷料焓修正',20,grey)
        label(597,912,f'{h.addW:+.2f} W',26,fg,True)
    # Physical coordinate triad, arrows all represent 0.6 mm
    c=np.array([978,905])
    for vec,l in zip(M.T,['x','y','z']):
        p=c+vec*.60;path([c,p],grey,3)
        vec=vec/np.linalg.norm(vec);q=np.array([-vec[1],vec[0]])
        path([p-vec*10+q*5,p,p-vec*10-q*5],grey,3)
        label(*(p+vec*19),l,23,fg,True,'mm')
    label(978,946,'轴长 0.6 mm',19,grey,False,'mm')
    label(1178,178,'基板俯视   /   x, y (mm)   ·   z = 0',25,fg,True)
    label(1868,178,f'≥ 1708 K    {int(a.n1708_top)} 区',22,cyan,True,'rm')
    for y in [-8,-7,-6]:label(1211,408-200*(y+7),str(y).replace('-','−'),18,grey,False,'rm')
    for x in [-13.5,-13,-12.5,-12,-11.5,-11,-10.5]:
        px=1525+200*(x+12)
        line(px,610,px,616,grey,1);label(px,635,f'{x:g}'.replace('-','−'),18,grey,False,'mm')
    draw.rectangle((1225,208,1825,608),outline='#6584a6',width=1)
    dots(1525,208,1525,608,'#c9cce4')
    cx=1525+1000*s
    draw.ellipse((cx-8,400,cx+8,416),outline=fg,width=2)
    line(cx-13,408,cx+13,408,fg,2);line(cx,395,cx,421,fg,2)
    cont(u,1708,plan)
    label(1178,673,'虚线  起点 x = −12 mm      十字  光斑中心      青线  液相线',20,grey)
    line(1178,700,1868,700,linecol,2)
    label(1178,739,'中心线吸收热流密度',24,fg,True)
    label(1868,739,'y = −7 mm    /    MW/m²',20,grey,False,'rm')
    Q=beam(Z,-7,s);G=g(Z,s)
    for j in [0,50,100]:
        py=935-1.6*j;line(1225,py,1825,py,linecol,1);label(1212,py,str(j),17,grey,False,'rm')
    for j in (0,100,200,300,400,500,600):line(1225+j,775,1225+j,935,linecol,1)
    dots(1525,775,1525,935,'#98acc7')
    for r,col,width in [(Q,'#c8d8ec',2),(G*Q,cyan,3),((1-G)*Q,gold,3)]:
        path(np.column_stack([np.arange(1225,1826),935-1.6*r]),col,width)
    for x,st,c in [(1180,'高斯总量',fg),(1360,f'基板  {h.beam0:.1f} W',gold),(1610,f'层顶  {h.beam1:.1f} W',cyan)]:
        line(x,974,x+26,974,c,3);label(x+36,974,st,20,c)
    label(54,999,'温度 / K',21,fg,True)
    im.paste(Image.fromarray(np.tile(lut[np.rint(np.linspace(2931.5,25000,878)).astype(int)],(16,1,1))),(182,987))
    for k in [293,800,1200,1500,1708,2000,2500]:
        x=182+(k-293)/2207*877;label(x,1023,str(k),17,grey,False,'mm')
    label(1178,1024,'横坐标与俯视图相同，功率为各面总积分',19,grey)
    line(53,1057,1867,1057,linecol,4);line(53,1057,53+1814*s/.06,1057,cyan,4)
    return im
if __name__=='__main__':
    video='--video' in sys.argv
    if video:
        p=subprocess.Popen([os.environ['FFMPEG'],'-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','30','-i','-','-an','-c:v','libx264','-threads','6','-preset','fast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart','A02_3D.mp4'],stdin=subprocess.PIPE)
        log=open('frames.csv','w',newline='');writer=csv.writer(log);writer.writerow(['frame','view','index','ms']);cnt=0
    for cut in (False,True):
        tag='section' if cut else 'surface'
        maps=build(cut)
        print(tag,flush=True)
        if not video:
            for s in [9.312,60]:
                frame(np.argmin(abs(t*1000-s)),cut,maps).save(f'preview_{tag}_{int(s)}.png')
        else:
            ids=np.argmin(abs(t[:,None]-np.linspace(0,.06,451)),axis=0)
            for s in [9.312,30,45.015,60]:
                i=np.argmin(abs(t*1000-s));frame(i,cut,maps).save(f'{tag}_{round(t[i]*1e6):05d}us.png')
            prev=-1
            for i in np.r_[ids,[len(t)-1]*44]:
                if i!=prev:buf=frame(i,cut,maps).tobytes();prev=i
                writer.writerow([cnt,tag,i,t[i]*1000]);cnt+=1
                p.stdin.write(buf)
    if video:
        p.stdin.close();log.close();assert p.wait()==0
        print('encoded',cnt,flush=True)

