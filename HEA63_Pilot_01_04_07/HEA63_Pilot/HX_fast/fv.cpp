// Screening only. SI enthalpy/heat, lengths in mm. ISO C++17, single thread.
// Command: fv.exe 2 1 01 28 results_dir   (cells/2mm, time divisor, build, tracks, fresh path)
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
 int n,div,nx,ny,N,bz,nz,ax,ay; double h,dt0;Axis x,y,z;
 Table ts{"inputs/SS316L_prior_hRel.txt",true},ta{"inputs/A_hRel.txt",true};
 Table ks{"inputs/SS316L_prior_k.txt",false},ka{"inputs/A_k.txt",false};
 vector<double>T,K,E,M,V,Q,G,peak,side,area,exposed,wx,wy;
 vector<int>active;vector<Link> edges; vector<Track> tr;
 double t=0,ein=0,lost=0,pkS=T0,pkA=T0,low=T0,rise2=-1,rise3=-1,maxPerr=0;
 long long steps=0;int done=0;
 FV(int nn,int dd,string id):n(nn),div(dd),h(2./n),tr(path(id)){
  must(n>=2&&n<=10&&div>=1&&div<=16,"n or divisor");x.plane(12,n);y.plane(8,n);
  z.e={-5,-3.5};for(int i=-n;i<=3*n;i++)z.e.push_back(i*h);z.done();
  bz=2+n; nz=(int)z.c.size();nx=x.c.size();ny=y.c.size();N=nx*ny;ax=(nx-12*n)/2;ay=(ny-8*n)/2;
  const int size=nz*N;T.assign(size,T0);E.assign(size,0);M=V=Q=G=side=E;
  K=E;peak=T;wx.resize(nx);wy.resize(ny);area.resize(N);exposed.resize(size);
  // Conservative conduction bound for g_face=min(gi,gj). k<=47.18; rho>=7868; dH/dT>=449.
  // 6*alpha/h^2 and linearized losses below 2900 K. No tiny-cell substeps.
  dt0=min(.006,.84/(6*13.4/(h*h)+3./h))/div;
  for(int k=0;k<nz;k++)for(int j=0;j<ny;j++)for(int i=0;i<nx;i++){
   int q=i+nx*j,l=q+k*N;
   area[q]=x.d[i]*y.d[j];if(k>=bz&&(i<ax||i>=nx-ax||j<ay||j>=ny-ay))continue;
   active.push_back(l);V[l]=area[q]*z.d[k];M[l]=1e-9*V[l]*(k>=bz?7868.878612:7904.);
   G[l]=k<bz;K[l]=k<bz?15:13.2;
   auto connect=[&](int other,double S,double a,double b){
    if(V[other]>0)edges.push_back({l,other,.002*S,a,b});
   };
   if(i)connect(l-1,y.d[j]*z.d[k],x.d[i],x.d[i-1]);
   if(j)connect(l-nx,x.d[i]*z.d[k],y.d[j],y.d[j-1]);
   if(k)connect(l-N,area[q],z.d[k],z.d[k-1]);
   int ix=k<bz?0:ax,iy=k<bz?0:ay;
   side[l]=z.d[k]*((i==ix||i==nx-1-ix?y.d[j]:0)+(j==iy||j==ny-1-iy?x.d[i]:0));
  }
 }
 double energy()const{double s=0;for(int a:active)s+=E[a];return s;}
 double volume()const{double s=0;for(int a:active)if(a>=bz*N)s+=G[a]*V[a];return s;}
 double top(int layer)const{
  double s=0;for(int j=ny/2-n;j<ny/2+n;j++)for(int i=nx/2-n;i<nx/2+n;i++)s+=T[i+nx*j+(bz+layer*n-1)*N];return s/(4*n*n);
 }
 vector<Col> stripe(const Track&r){
  vector<Col> out;bool horizontal=(r.l!=2);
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
  double L=(r.u-r.t)*5,front=(time-r.t)*5;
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
 double cooling(double a)const{return (15+.4*5.670374419e-8*(a+T0)*(a*a+T0*T0))*(a-T0);}
 void step(double to,const Track*r,const vector<Col>&strip,int maxL){
  double dt=to-t;int last=(bz+maxL*n)*N;
  for(auto e:edges){
   int i=e.i;if(i>=last)break;
   int j=e.j;double g=min(G[i],G[j]);if(!g)continue;
   double f=g*e.area*(T[i]-T[j])/(e.di/K[i]+e.dj/K[j]);Q[j]+=f;Q[i]-=f;
  }
  if(r){double u=(.5*(t+to)-r->t)/(r->u-r->t);gauss(x,r->x+(r->X-r->x)*u,wx);gauss(y,r->y+(r->Y-r->y)*u,wy);}
  double pow=0,loss=0;
  for(int j=0,q=0;j<ny;j++)for(int i=0;i<nx;i++,q++){
   double P=r?576*wx[i]*wy[j]:0;int plate=q+(bz-1)*N;
   for(int l=0;l<=maxL;l++){
    int v=plate+l*n*N;double w=G[v]-(l<maxL?G[v+N]:0.);
    if(w<=0)continue;
    double a=area[q]*1e-6*w*cooling(T[v]);
    Q[v]+=P*w-a;loss+=a;pow+=P*w;
   }
   double f=500e-6*area[q]*(T[q]-T0);Q[q]-=f;loss+=f;
  }
  // Lateral external faces plus exposed steps between tracks. No vertical moving front within a strip.
  for(int i:active){
   if(i>=last)break;
   if(!G[i])continue;
   double A=side[i]*G[i];
   if(i>=bz*N){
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
  maxPerr=max(maxPerr,abs(pow-(r?576:0)));ein+=pow*dt;lost+=loss*dt;t=to;steps++;
 }
 void run(int count,fs::path out){
  must(count>=1&&count<=28&&done<count,"track count");
  must(fs::create_directories(out),"new directory required");
  ofstream hst(out/"history.csv"),log(out/"segments.csv");
  log<<"segment,t_s,steps,wall_s,Ein_J,loss_J,U_J,active_mm3,SSpeak_K,Apeak_K,min_K\n"<<setprecision(15);
  hst<<"t_s,SScenter_K,SSquarter_K,A1center_K,A2center_K,A3center_K,track_SS_K,track_A_K\n"<<setprecision(12);
  auto start=Timer::now();double next=t;
  auto snap=[&](){
    hst<<t;
    for(auto p:array<array<double,3>,7>{{{0,0,-.25},{-6,0,-.25},{0,0,1},{0,0,3},{0,0,5},{0,-7,-.25},{0,-7,1}}}){
      int v=x.near(p[0])+nx*y.near(p[1])+N*z.near(p[2]);hst<<',';if(G[v]>.01)hst<<T[v];
    }hst<<'\n';
  };
  snap();
  auto seg=[&](string key,double stop,const Track*r,int layer){
   vector<Col> strip;if(r)strip=stripe(*r);
   double first=t;int m=(int)ceil((stop-t)/dt0-1e-10);
   for(int j=1;j<=m;j++){
    step(j==m?stop:first+(stop-first)*j/m,r,strip,layer);
    if(t>=next-1e-10||j==m){snap();next=t+(r?.01:.05);}
   }
   log<<key<<','<<t<<','<<steps<<','<<chrono::duration<double>(Timer::now()-start).count()<<','<<ein<<','<<lost<<','<<energy()<<','<<volume()<<','<<pkS<<','<<pkA<<','<<low<<endl;
   must(abs(energy()+lost-ein)<1e-6*max(ein,1.)&&low>=293.14&&maxPerr<1e-6,"energy or temperature");
  };
  for(int k=done;k<count;k++){
    auto r=tr[k];if(t<r.t-1e-8){seg("wait"+to_string(r.l),r.t,nullptr,r.l-1);(r.l==2?rise2:rise3)=top(r.l-1)-T0;}
    seg("laser"+to_string(k+1),r.u,&r,r.l);done=k+1;
    must(abs(volume()-ein/576*20)<1e-4,"mass gate");
  }
  if(count==28)seg("cool",255.2,nullptr,3);
  double wall=chrono::duration<double>(Timer::now()-start).count();
  ofstream section(out/"section.csv");section<<"y_mm,z_mm,peak_K\n";
  for(int j=ay;j<ny-ay;j++)for(int k=0;k<bz;k++){
   int q=nx/2+nx*j+N*k;section<<setprecision(10)<<y.c[j]<<','<<z.c[k]<<','<<max(peak[q-1],peak[q])<<'\n';
  }
  ofstream f(out/"result.json");
  f<<setprecision(14)<<"{\"grade\":\"SCREEN_ONLY\",\"n\":"<<n<<",\"h_mm\":"<<h<<",\"cells\":"<<active.size()<<",\"dt_cap_s\":"<<dt0<<",\"steps\":"<<steps<<",\"t_s\":"<<t<<",\"Ein_J\":"<<ein<<",\"volume_mm3\":"<<volume()<<",\"residual_J\":"<<energy()+lost-ein<<",\"peakSS_K\":"<<pkS<<",\"peakA_K\":"<<pkA<<",\"min_K\":"<<low<<",\"rise2_proxy_K\":"<<rise2<<",\"rise3_proxy_K\":"<<rise3<<",\"wall_s_this_part\":"<<wall<<"}\n";
  cout<<out<<" seconds "<<wall<<" peak SS "<<pkS<<" peak A "<<pkA<<endl;
 }
};
int main(int ac,char**av){
 try{
  must(ac==6||ac==7,"fv n divisor build|all tracks output [dt_ceiling]");
  double overrideDt=ac==7?stod(av[6]):.006;must(overrideDt>=1e-6&&overrideDt<=.006,"dt cap");
  int n=stoi(av[1]),div=stoi(av[2]),count=stoi(av[4]);string id=av[3];fs::path out=av[5];
  if(id!="all"){FV solo(n,div,id);solo.dt0=min(solo.dt0,overrideDt);solo.run(count,out);return 0;}
  must(count==28,"all requires 28");FV trunk(n,div,"01");trunk.dt0=min(trunk.dt0,overrideDt);trunk.run(8,out/"shared");
  for(string b:{"01","04","07"}){FV copy=trunk;copy.tr=path(b);copy.run(28,out/b);}
 }catch(exception&e){cerr<<e.what()<<endl;return 1;}
}
