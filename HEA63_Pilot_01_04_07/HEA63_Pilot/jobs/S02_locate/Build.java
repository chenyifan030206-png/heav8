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
 Model m=ModelUtil.loadCopy("Read","../S02_ref1/result.mph");
 System.out.println("TIMES "+java.util.Arrays.toString(m.sol("sol1").getPVals()));
    double[] ts=m.sol("sol1").getPVals();
    for(String tag:new String[]{"MindomA","MindomSS","MaxdomA","MaxdomSS"}){
      var n=m.result().numerical(tag);n.set("includepos",true);
      double[][] a=n.getReal();
      System.out.println("POS "+tag+" "+Arrays.deepToString(a));
    }
    for(String frac:new String[]{"0.001","0.1","0.5","0.99"}){
      var n=m.result().numerical("MindomA");n.set("includepos",false);
      n.set("expr",new String[]{"if(gBirth>"+frac+",T,pInit)"});
      System.out.println("THRESH "+frac+" "+Arrays.toString(n.getReal()[0]));
    }
 m.save("result.mph");
 }
}
