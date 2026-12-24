// Screening only. SI enthalpy/heat, lengths in mm. ISO C++17, single thread.
// See README.md for CLI, assumptions and status.
#include <array>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <sstream>
#include <string>
#include <vector>
#include <stdexcept>
using namespace std;
using Timer=chrono::steady_clock;
namespace fs=std::filesystem;
constexpr double T0=293.15;
void must(bool ok,const string& msg){if(!ok) throw runtime_error(msg);}
struct Table{
 vector<double>x,y; vector<int> idx; double inv;
 Table(string file,bool invert){
  ifstream f(file);double a,b;
  while(f>>a>>b){if(invert)swap(a,b);must(x.empty()||a>x.back(),"table order");x.push_back(a);y.push_back(b);}
  must(x.size()>10,"missing property "+file);inv=8192./(x.back()-x.front());
  int i=0;for(int j=0;j<=8192;j++){double t=x.front()+j/inv;while(i+2<(int)x.size()&&x[i+1]<t)++i;idx.push_back(i);}
 }
 double operator()(double a)const{
  if(!(a>=x.front()-1e-7&&a<=x.back()+1e-7))throw runtime_error("property range "+to_string(a)+"; REJECT");
  int i=idx[max(0,min(8192,int((a-x.front())*inv)))];
  while(i+2<(int)x.size()&&x[i+1]<a)++i;
  return y[i]+(y[i+1]-y[i])*((a-x[i])/(x[i+1]-x[i]));
 }
};
struct Axis{
 vector<double> e,d,c;
 void done(){for(size_t i=1;i<e.size();++i){d.push_back(e[i]-e[i-1]);c.push_back(.5*(e[i]+e[i-1]));}}
 void plane(int half,int n){
  for(int i=-(half/2+1)*n;i<=(half/2+1)*n;i++)e.push_back(i*2./n);
  double v=2./n;
  while(e.back()<99.9999){v=min(9.,v*1.45);double t=e.back()+v;if(100-t<2./n)t=100;e.push_back(t);e.insert(e.begin(),-t);}
  done();
 }
 int near(double a)const{int k=0;for(int i=1;i<(int)c.size();i++)if(abs(c[i]-a)<abs(c[k]-a))k=i;return k;}
};
struct Track{int l,n;double t,u,x,y,X,Y,p,v;};
vector<Track> path(string id){
 vector<Track> tr;ifstream f("inputs/tracks.csv");string line;
 getline(f,line);while(getline(f,line)){
  replace(line.begin(),line.end(),',',' ');istringstream in(line);string b;Track r;
  in>>b;if(b!=id)continue;
  must(bool(in>>r.l>>r.n>>r.t>>r.u>>r.x>>r.y>>r.X>>r.Y>>r.p>>r.v),"path");
  must(abs(hypot(r.X-r.x,r.Y-r.y)-(r.u-r.t)*r.v)<1e-7&&r.p==1800&&r.v==5,"invalid track");tr.push_back(r);
 }
 must(tr.size()==28,"track count");return tr;
}
struct Link{int i,j;double area,di,dj;}; // area converted once for W/K
struct Col{int q;double s;};
struct FV{
 bool upgrade=true,dark=false,shortRun=false;
 double initial=T0, power=1800, velocity=5, width=.4, tStop=0., ambient=T0, e0=0;
 double eta=.32;double hfix=500;
 vector<double> illum;
 // Every face has an area fraction and a power-weighted fraction. They coincide on a full cell.

 int n,div,nx,ny,N,bz,nz,ax,ay; double h,dt0;Axis x,y,z;
 Table ts{"inputs/SS316L_prior_hRel.txt",true},ta{"inputs/A_hRel.txt",true};
 Table ks{"inputs/SS316L_prior_k.txt",false},ka{"inputs/A_k.txt",false};
 vector<double>T,K,E,M,V,Q,G,peak,side,area,exposed,wx,wy;
 vector<int>active;vector<Link> edges; vector<Track> tr;
 double t=0,ein=0,lost=0,pkS=T0,pkA=T0,low=T0,rise2=-1,rise3=-1,maxPerr=0;
 long long steps=0;int done=0;
 FV(int nn,int dd,string id,bool up=true,double stop=0):upgrade(up),shortRun(stop>0),tStop(stop),n(nn),div(dd),h(2./n),tr(path(id)){
  must(n>=2&&n<=24&&div>=1&&div<=16,"n or divisor");x.plane(12,n);y.plane(8,n);
  // For an inlet-only calculation retain the whole steel plate. Coarsen outside a patch;
  // no laterally truncated adiabatic boundary. Only first track uses a deposition grid.
  if(shortRun&&n>4){
   auto patch=[&](Axis &a,double left,double right){
    a=Axis();int num=lround((right-left)/h);
    for(int k=0;k<=num;k++)a.e.push_back(left+k*h);
    for(int side:{-1,1}){
     double v=h;
     while(true){double z=side<0?-a.e.front():a.e.back(); if(z>=99.999999)break;
      v=min(9.,v*1.4);double u=(100-z-v<h)?100:z+v;
      if(side<0)a.e.insert(a.e.begin(),-u);else a.e.push_back(u);
     }
    }
    a.done();
   };
   patch(x,-14,-8);patch(y,-10,-4);
  }
  z.e={-5,-3.5};for(int i=-n;i<=(shortRun?1:3)*n;i++)z.e.push_back(i*h);z.done();
  bz=2+n; nz=(int)z.c.size();nx=x.c.size();ny=y.c.size();N=nx*ny;ax=(nx-12*n)/2;ay=(ny-8*n)/2;
  if(shortRun&&n>4){
    ax=int(lower_bound(x.e.begin(),x.e.end(),-12.-1e-7)-x.e.begin());
    ay=int(lower_bound(y.e.begin(),y.e.end(),-8.-1e-7)-y.e.begin());
  }
  const int size=nz*N;illum.assign(N,0);T.assign(size,T0);E.assign(size,0);M=V=Q=G=side=E;
  K=E;peak=T;wx.resize(nx);wy.resize(ny);area.resize(N);exposed.resize(size);
  // Conservative conduction bound for g_face=min(gi,gj). k<=47.18; rho>=7868; dH/dT>=449.
  // 6*alpha/h^2 and linearized losses below 2900 K. No tiny-cell substeps.
  dt0=min(.006,.84/((upgrade?7:6)*13.4/(h*h)+3./h))/div;
  for(int k=0;k<nz;k++)for(int j=0;j<ny;j++)for(int i=0;i<nx;i++){
   int q=i+nx*j,l=q+k*N;
   area[q]=x.d[i]*y.d[j];if(k>=bz&&(shortRun?(x.c[i]<-12||x.c[i]>=-8||y.c[j]<-8||y.c[j]>=-6):(i<ax||i>=nx-ax||j<ay||j>=ny-ay)))continue;
   active.push_back(l);V[l]=area[q]*z.d[k];M[l]=1e-9*V[l]*(k>=bz?7868.878612:7904.);
   G[l]=k<bz;K[l]=k<bz?15:13.2;
   if(shortRun&&k>=bz){
      side[l]=h*((x.c[i]<-12+h||x.c[i]>-8-h?h:0)+(y.c[j]<-8+h||y.c[j]>-6-h?h:0));
   }
   auto connect=[&](int other,double S,double a,double b){
    if(V[other]>0)edges.push_back({l,other,.002*S,a,b});
   };
   if(i)connect(l-1,y.d[j]*z.d[k],x.d[i],x.d[i-1]);
   if(j)connect(l-nx,x.d[i]*z.d[k],y.d[j],y.d[j-1]);
   if(k)connect(l-N,area[q],z.d[k],z.d[k-1]);
   int ix=k<bz?0:ax,iy=k<bz?0:ay;
   if(!shortRun||k<bz)side[l]=z.d[k]*((i==ix||i==nx-1-ix?y.d[j]:0)+(j==iy||j==ny-1-iy?x.d[i]:0));
  }
 }
 double energy()const{double s=0;for(int a:active)s+=E[a];return s;}
 double volume()const{double s=0;for(int a:active)if(a>=bz*N)s+=G[a]*V[a];return s;}
 double top(int layer)const{
  double s=0;for(int j=ny/2-n;j<ny/2+n;j++)for(int i=nx/2-n;i<nx/2+n;i++)s+=T[i+nx*j+(bz+layer*n-1)*N];return s/(4*n*n);
 }
 vector<Col> stripe(const Track&r){
  vector<Col> out;bool horizontal=(r.l!=2);
  if(shortRun){for(int i=0;i<N;i++)if(V[bz*N+i]>0)out.push_back({i,abs(x.c[i%nx]+12)});return out;}
  for(int j=ay;j<ny-ay;j++)for(int i=ax;i<nx-ax;i++){
   if((horizontal?abs(y.c[j]-r.y):abs(x.c[i]-r.x))<1.-1e-7)
    out.push_back({i+nx*j,horizontal?abs(x.c[i]-r.x):abs(y.c[j]-r.y)});
  }
  must((int)out.size()==(horizontal?12:8)*n*n,"stripe");return out;
 }
 void update(const vector<Col>&strip,const Track&r,double time){
  // 8-point quadrature on the moving portion; account for full and empty subintervals.
  static const double a[]={.18343464249565,.52553240991633,.79666647741363,.96028985649754};
  static const double b[]={.36268378337836,.31370664587789,.22238103445337,.10122853629038};
  double L=(r.u-r.t)*r.v,front=(time-r.t)*r.v;
  if(upgrade){
   // Integrate g and Gaussian*g independently, breaking at both truncated birth windows.
   // Reuse 1D quadrature across identical columns of the same scan stripe.
   double last=-1,frac=0,zfrac=0;
   for(auto c:strip){
    if(abs(c.s-last)>1e-9){
     last=c.s;double lo=c.s-h*.5,hi=c.s+h*.5,w=width/2;
     frac=zfrac=0;
     if(time>=r.u-1e-10||front-w>=hi)frac=zfrac=1;
     else if(front+w>lo){
      double knots[]={lo,hi,clamp(front-w,lo,hi),clamp(front+w,lo,hi),clamp(w,lo,hi),clamp(L-w,lo,hi)};
      sort(knots,knots+6);double den=0;
      for(int j=0;j<5;j++)if(knots[j+1]>knots[j]){
       double d=(knots[j+1]-knots[j])*.5,xc=knots[j]+d;
       for(int m=0;m<4;m++)for(int sign:{-1,1}){
        double f=xc+sign*d*a[m],l=max(0.,f-w),u=min(L,f+w);
        double v=clamp((front-l)/(u-l),0.,1.),g=v*v*(3-2*v);
        double wq=d*b[m],flux=exp(-.5*(f-front)*(f-front));
        frac+=wq*g/h;den+=wq*flux;zfrac+=wq*g*flux;
       }
      }
      zfrac/=den;
     }
    }
    illum[c.q]=zfrac;
    int l=c.q+(bz+(r.l-1)*n)*N;
    for(int k=0;k<n;k++,l+=N)G[l]=frac;
   }
   return;
  }
  for(auto c:strip){
   double lo=c.s-h*.5,hi=c.s+h*.5,g=0;
   if(time>=r.u-1e-10||front-.2>=hi)g=1;
   else if(front+.2>lo){
    double p=max(lo,front-.2),q=min(hi,front+.2);
    g=(p-lo)/h;
    for(int m=0;m<4;m++)for(int sign:{-1,1}){
      double s=.5*(p+q+sign*a[m]*(q-p));double l=max(0.,s-.2),u=min(L,s+.2);
      double f=clamp((front-l)/(u-l),0.,1.);
      g+=.5*(q-p)/h*b[m]*f*f*(3-2*f);
    }
   }
   int j=c.q+N*(bz+(r.l-1)*n);
   for(int k=0;k<n;k++,j+=N)G[j]=g;
  }
 }
 void gauss(const Axis&d,double v,vector<double>&w){
  double prev=-1;
  for(int i=0;i<(int)w.size();i++){
   double a=erf((d.e[i+1]-v)/sqrt(2.));w[i]=.5*(a-prev);prev=a;
  }
 }
 double cooling(double a)const{return (15+.4*5.670374419e-8*(a+ambient)*(a*a+ambient*ambient))*(a-ambient);}
 void step(double to,const Track*r,const vector<Col>&strip,int maxL){
  double dt=to-t;int last=(bz+maxL*n)*N;
  if(upgrade&&r)update(strip,*r,.5*(t+to));
  for(auto e:edges){
   int i=e.i;if(i>=last)break;
   int j=e.j;double g=min(G[i],G[j]);if(!g)continue;
   double f;
   if(upgrade&&i-j==N&&G[i]<1&&G[j]>G[i]){
    // Continuous face temperature, k_up scaled by area-weighted birth.
    f=e.area*(T[i]-T[j])/(e.di/(K[i]*G[i])+e.dj/(K[j]*G[j]));
   }else f=g*e.area*(T[i]-T[j])/(e.di/K[i]+e.dj/K[j]);Q[j]+=f;Q[i]-=f;
  }
  if(r){double u=(.5*(t+to)-r->t)/(r->u-r->t);gauss(x,r->x+(r->X-r->x)*u,wx);gauss(y,r->y+(r->Y-r->y)*u,wy);}
  double pow=0,loss=0;
  for(int j=0,q=0;j<ny;j++)for(int i=0;i<nx;i++,q++){
   double P=r&&!dark?power*eta*wx[i]*wy[j]:0;int plate=q+(bz-1)*N;
   for(int l=0;l<=maxL;l++){
    int v=plate+l*n*N;double w=G[v]-(l<maxL?G[v+N]:0.);
    if(w<=0)continue;
    double a=area[q]*1e-6*w*cooling(T[v]);
    double part=w;
    if(upgrade&&r&&l==maxL-1&&G[v+N]>0&&G[v+N]<1)part=1-illum[q];
    if(upgrade&&r&&l==maxL&&G[v]<1)part=illum[q];
    double net=P*part-a;
    if(upgrade&&l<maxL&&G[v+N]>0){
      double ratio=G[v+N]*K[v+N]/(K[v]+G[v+N]*K[v+N]);
      Q[v+N]+=net*ratio;net*=1-ratio;
    }
    Q[v]+=net;loss+=a;pow+=P*part;
   }
   double f=hfix*1e-6*area[q]*(T[q]-ambient);Q[q]-=f;loss+=f;
  }
  // Lateral external faces plus exposed steps between tracks. No vertical moving front within a strip.
  for(int i:active){
   if(i>=last)break;
   if(!G[i])continue;
   double A=side[i]*G[i];
   if(!shortRun&&i>=bz*N){
    int l=(i/N-bz)/n;int q=i%N;int u=q%nx-ax,v=q/nx-ay;
    int row=l==1?u:v,off=l==1?1:nx,width=(l==1?12:8)*n;
    if(row%n==0&&row>0)A+=h*h*max(0.,G[i]-G[i-off]);
    if(row%n==n-1&&row<width-1)A+=h*h*max(0.,G[i]-G[i+off]);
   }
   if(A>0){double a=A*1.e-6*cooling(T[i]);Q[i]-=a;loss+=a;}
  }
  if(r)update(strip,*r,to);
  for(int i:active){
   if(i>=last)break;
   if(!G[i])continue;
   E[i]+=Q[i]*dt;Q[i]=0;
   double a=E[i]/(G[i]*M[i]);bool ss=i<bz*N;
   double v=ss?ts(a):ta(a);
   T[i]=v;K[i]=ss?ks(v):ka(v);peak[i]=max(peak[i],v);low=min(low,v);
   if(ss)pkS=max(pkS,v);else pkA=max(pkA,v);
  }
  maxPerr=max(maxPerr,abs(pow-(r&&!dark?eta*power:0)));ein+=pow*dt;lost+=loss*dt;t=to;steps++;
 }

 vector<array<double,7>> trace;
 void record(){
   array<double,7> row{};row[0]=t;
   for(int i=0;i<6;i++){
    // fixed physical location, trilinear on the 2/3 mm local mesh
    auto loc=[&](Axis &a,double v){int k=lower_bound(a.c.begin(),a.c.end(),v)-a.c.begin()-1;
       return pair<int,double>(k,(v-a.c[k])/(a.c[k+1]-a.c[k]));};
    auto [u,r]=loc(x,.5);auto [v,s]=loc(y,.5);auto [w,l]=loc(z,i+.5);
    double sum=0;bool valid=true;
    for(int a=0;a<2;a++)for(int b=0;b<2;b++)for(int c=0;c<2;c++){
     int idx=u+a+nx*(v+b)+N*(w+c);valid=valid&&G[idx]>=.99;
     sum+=T[idx]*(a?r:1-r)*(b?s:1-s)*(c?l:1-l);
    }
    row[i+1]=valid?sum:0;
   }
   trace.push_back(row);
 }
 void advance(double dur,int layer,const Track*r=nullptr){
  vector<Col> z;if(r)z=stripe(*r);
  double start=t;int count=ceil(dur/dt0-1e-10);
  for(int j=1;j<=count;j++){step(start+dur*j/count,r,z,layer);record();}
  must(low>=293.14&&abs(energy()+lost-ein)<1e-5&&maxPerr<1e-6,"balance");
 }
 void scan(int l){
  for(auto r:tr)if(r.l==l){
    r.t=t;r.v=velocity;r.u=t+hypot(r.x-r.X,r.y-r.Y)/velocity;advance(r.u-t,l,&r);
  }
  must(abs(volume()-768*l)<1e-5&&abs(ein-192*l*power*eta/velocity)<1e-5,"geometry");
 }
 double box(int layer){
  double sum=0;
  for(int k=0;k<n;k++)for(int j=ny/2-n;j<ny/2+n;j++)for(int i=nx/2-n;i<nx/2+n;i++)
    sum+=T[i+nx*j+(bz+(layer-1)*n+k)*N]-T0;
  return sum/(4*n*n*n);
 }
};
int main(int ac,char**v){
 try{
 must(ac>=11,"P speed eta hfix k H n dt complete");
 FV f(stoi(v[7]),1,"01");f.power=stod(v[1]);f.velocity=stod(v[2]);f.eta=stod(v[3]);f.hfix=stod(v[4]);must(f.eta>0&&f.eta<1&&f.hfix>=50&&f.hfix<=1500,"eta or hfix");
 string k=v[5],c=v[6];if(k!="nom")f.ka=Table("inputs/k_"+k,false);if(c!="nom")f.ta=Table("inputs/H_"+c,true);
 for(int i:f.active)if(i>=f.bz*f.N)f.K[i]=f.ka(T0);
 f.dt0=min(f.dt0,stod(v[8]));
 int a=atoi(v[9]);must(a>=1&&a<=180,"wait");
 f.scan(1); f.advance(a,1);f.scan(2);
 int last=0;
 vector<int> waits{10,40,70}; if(ac>11){waits.clear();for(int j=11;j<ac;j++)waits.push_back(stoi(v[j]));}
 for(int b:waits){must(b>last&&b<=180,"order");
   f.advance(b-last,2);last=b;
   FV g=f;auto R2=g.top(2)-T0;double before=g.energy();g.scan(3);
   double end=g.t;
   cout<<setprecision(14)<<a<<','<<b<<','<<g.box(1)<<','<<g.box(2)<<','<<g.box(3)<<','<<end;
   g.advance(60,3);
   cout<<','<<g.ein<<','<<g.volume()<<','<<g.energy()+g.lost-g.ein<<','<<g.low<<','<<g.trace.size()<<","<<R2<<","<<before<<endl;
   ofstream out(string(v[10])+"/"+to_string(b)+".bin",ios::binary);
   out.write((char*)g.trace.data(),g.trace.size()*7*sizeof(double));must(out.good(),"trace");
 }
 }catch(exception&e){cerr<<e.what();return 1;}
}
