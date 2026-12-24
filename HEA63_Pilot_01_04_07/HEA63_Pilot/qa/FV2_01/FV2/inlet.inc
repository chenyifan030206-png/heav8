 // 60/120 ms diagnostic. Trilinear interpolation, one-sided nearest center on a domain edge.
 double sample(double a,double b,double c)const{
   auto pair=[](const Axis&axis,double v){
    auto it=lower_bound(axis.c.begin(),axis.c.end(),v);
    int i=clamp((int)(it-axis.c.begin())-1,0,(int)axis.c.size()-2);
    double u=clamp((v-axis.c[i])/(axis.c[i+1]-axis.c[i]),0.,1.);
    return array<double,2>{double(i),u};
   };
   auto X=pair(x,a),Y=pair(y,b),Z=pair(z,c);double sum=0,w=0;
   for(int i=0;i<2;i++)for(int j=0;j<2;j++)for(int k=0;k<2;k++){
    int v=int(X[0])+i+nx*(int(Y[0])+j)+N*(int(Z[0])+k);
    if(!(G[v]>0)||((v>=bz*N)!=(c>0)))continue;
    double r=(i?X[1]:1-X[1])*(j?Y[1]:1-Y[1])*(k?Z[1]:1-Z[1]);w+=r;sum+=r*T[v];
   }
   return w>1e-12?sum/w:-1;
 }
 void inlet(const string& mode,fs::path out){
   dark=mode=="cold"||mode=="zero";
   if(mode=="cold"){
     ambient=initial=500;
     Table hs("inputs/SS316L_prior_hRel.txt",false);
     for(int i:active)if(i<bz*N){E[i]=M[i]*hs(500);T[i]=500;K[i]=ks(500);}
   }
   must(fs::create_directories(out),"fresh output folder");ofstream f(out/"history.csv");
   f<<"TIMES,SS_cell,SS_face,A_cell,A_face,active,beam1,steel_change,stored,Ein,loss,residual,min_cell,max_cell,entry0,entry1,entry2,entry3,entry4,entry5\n"<<setprecision(13);
   auto r=tr[0];auto strip=stripe(r);int count=int(ceil(tStop/dt0-1e-10));e0=energy();
   auto start=Timer::now();
   for(int l=0;l<=count;l++){
     if(l>0)step(tStop*l/count,&r,strip,1);
     double cellSS=0,faceSS=0,cellA=0,faceA=0,lo=1e9,hi=-1,steel=0,stored=0,topPower=0;
     for(int i:active){
       if(G[i]<=0)continue;
       lo=min(lo,T[i]);hi=max(hi,T[i]);
       if(i<bz*N){cellSS=max(cellSS,T[i]);steel+=E[i];}
       else {stored+=E[i];if(G[i]>.01)cellA=max(cellA,T[i]);}
     }
     gauss(x,-12+velocity*t,wx);gauss(y,-7,wy);
     for(int q=0;q<N;q++){
       int a=q+(bz-1)*N,u=a+N;double g=G[u],P=dark?0:.32*power*wx[q%nx]*wy[q/nx];
       double part=upgrade?illum[q]:g;topPower+=P*part;
       // Flux-balanced, quasi-steady face reconstruction. Not a solved nodal temperature.
       double Hs=2*K[a]*.001*area[q]/h,Hu=2*K[u]*g*.001*area[q]/h;
       double face=(Hs*T[a]+Hu*T[u]+P*(1-part)-(1-g)*area[q]*1e-6*cooling(T[a]))/(Hs+Hu);
       faceSS=max(faceSS,face);
       if(g>.01){
         int v=u+(n-1)*N;
         double top=T[v]+(P*part-g*area[q]*1e-6*cooling(T[v]))*h/(.002*K[v]*area[q]*g);
         faceA=max(faceA,max(top,face));
       }
     }
     if(l==0){faceSS=cellSS;faceA=0;}
     must(lo>=293.14&&hi<=(mode=="cold"?500.01:2900)&&maxPerr<1e-6,"range or power");
     f<<t<<','<<cellSS<<','<<faceSS<<','<<cellA<<','<<faceA<<','<<volume()<<','<<topPower<<','<<steel-e0<<','<<stored<<','<<ein<<','<<lost<<','<<steel-e0+stored-ein+lost<<','<<lo<<','<<hi;
     for(auto p:array<array<double,3>,6>{{{-11.180876619194661,-7.264281211259299,-.24690389409317773},{-12.,-7.6043934548098004,.5002037391334975},{-12.,-7.,-.25},{-11.75,-7.,1.9},{-11.5,-7.,-.25},{-11.5,-7.,-.5}}}){
       double val=sample(p[0],p[1],p[2]);
       f<<',';if(val>=0)f<<val;
     }f<<'\n';
   }
   cout<<out<<" seconds "<<chrono::duration<double>(Timer::now()-start).count()<<endl;
 }
