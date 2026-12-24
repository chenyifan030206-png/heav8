import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.Arrays;
public class Build {
  static double[] integral(Model m,String tag,String sel,String expr,String unit){
    boolean vol=sel.startsWith("dom");
    m.result().numerical().create(tag,vol?"IntVolume":"IntSurface");
    var n=m.result().numerical(tag);n.selection().named(sel);
    n.set("expr",new String[]{expr});n.set("unit",new String[]{unit});
    n.set("intorder",8);
    double[] a=n.getReal()[0]; System.out.println(tag+" "+java.util.Arrays.toString(a));return a;
  }
  static void extrema(Model m){
    for(String s:new String[]{"domSS","domA"})for(String k:new String[]{"Max","Min"}){
      String tag=k+s;m.result().numerical().create(tag,k+"Volume");
      var n=m.result().numerical(tag);n.selection().named(s);
      n.set("expr",new String[]{s.equals("domA")?"if(gBirth>0.01,T,pInit)":"T"});
      n.set("unit",new String[]{"K"});System.out.println(tag+" "+java.util.Arrays.toString(n.getReal()[0]));
    }
  }
  static double[][][] interp(Model m,String tag,double[][] pts,String... expr){
    m.result().numerical().create(tag,"Interp");var n=m.result().numerical(tag);
    n.set("expr",expr);n.setInterpolationCoordinates(pts);return n.getData();
  }
  static void probes(Model m){
    double[] ts=m.sol("sol1").getPVals();
    double[][] pts={{0,0,0,0,0,0,0,0,0,0,0,-10,10,0,0},
      {0,0,0,0,0,1,1,1,0,0,0,-7,7,12,25},
      {-.1,-.5,-1,-2,-4.9,1,3,5,1,3,5,-.2,-.2,-.2,-.2}};
    double[][][] a=interp(m,"thermal",pts,"T","if(z<=0[mm],1,gBirth)","if(z<=0[mm],ss_fL(T),a_fL(T))","x/1[mm]","z/1[mm]");
    for(int k=0;k<ts.length;k++)for(int i=0;i<15;i++){
      if(Math.abs(a[3][k][i]-pts[0][i])+Math.abs(a[4][k][i]-pts[2][i])>1e-5||!Double.isFinite(a[0][k][i]))throw new IllegalStateException("coordinate "+i);
      double g=a[1][k][i];
      System.out.println("PROBE "+ts[k]+",P"+(i<9?"0":"")+(i+1)+","+pts[0][i]+","+pts[1][i]+","+pts[2][i]+","+g+","+(g>0?a[0][k][i]:"")+","+(g>0?a[2][k][i]:""));
    }
  }
  static void balance(Model m){
    integral(m,"steel","domSS","rhoSS*ss_hRel(T)","J");
    integral(m,"stored","domA","rhoA*bCPilot*a_hRel(T)","J");
    integral(m,"active","domA","gBirth","mm^3");
    integral(m,"feedW","domA","rhoA*(1-pDcap)*dgBirth*a_hRel(pFeed)","W");
    integral(m,"addW","domA","qAddPilot","W/m^3*m^3");
    integral(m,"fixW","bottomContact","-qFixPilot","W");
    for(int j=0;j<6;j++){
      String s=j<4?"faceZ"+j:(j==4?"plateSides":"sideSteps");
      String w=j<4?"exposeP"+j:(j==4?"1":"wallG");
      if(j<4)integral(m,"beam"+j,s,w+"*qPilot","W");
      integral(m,"conv"+j,s,w+"*pHconv*(T-pAmb)","W");
      integral(m,"rad"+j,s,w+"*pEmiss*5.670374419e-8[W/(m^2*K^4)]*(T^4-pAmb^4)","W");
    }
  }
 public static void main(String[] args)throws Exception{
 Model m=ModelUtil.loadCopy("Read","../S01_flux/result.mph");
 System.out.println("TIMES "+java.util.Arrays.toString(m.sol("sol1").getPVals()));
    var v=m.component("comp1").variable("pathA");
    v.set("centerTest","2*pEta*1800[W]/(pi*pRadius^2)*exp(-2*(x^2+y^2)/pRadius^2)");
    double[] sum=new double[14];
    for(int j=0;j<4;j++){
      double[] b=integral(m,"center"+j,"faceZ"+j,"exposeP"+j+"*centerTest","W");
      for(int i=0;i<b.length;i++)sum[i]+=b[i];
    }
    System.out.println("CENTER "+Arrays.toString(sum));
    double[][] pts={{-12,-11.9,0,0,12,12.1,0},{-7,-7,-7,0,7,7,8},{0,0,0,0,0,0,0}};
    double[][][] x=interp(m,"weights",pts,"exposeP0","exposeP1","exposeP2","exposeP3");
    for(int k=0;k<14;k++)for(int i=0;i<7;i++){
      double total=0;
      for(int j=0;j<4;j++){double w=x[j][k][i];if(!(w>=-1e-9&&w<=1+1e-9))throw new IllegalStateException("weight "+w);total+=w;}
      if(Math.abs(total-1)>1e-9)throw new IllegalStateException("sum "+total);
    }
    System.out.println("WEIGHTS_OK 98 half="+x[1][2][2]);
 m.save("result.mph");
 }
}
