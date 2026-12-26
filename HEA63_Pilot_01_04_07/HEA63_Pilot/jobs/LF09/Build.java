import com.comsol.model.*;
import com.comsol.model.util.*;
public class Build{
 public static void main(String[] args) throws Exception{
  Model m=ModelUtil.create("Patch");m.component().create("comp1",true);var c=m.component("comp1");
  c.geom().create("geom1",3);var g=c.geom("geom1");g.lengthUnit("mm");
  g.create("b","Block");g.feature("b").set("size",new double[]{0.18,0.18,1});g.run();
  c.mesh().create("mesh1");var mesh=c.mesh("mesh1");
  var size=mesh.feature("size");size.set("custom","on");size.set("hmax","0.042");size.set("hmin","0.005");
  mesh.create("ft","FreeTet");mesh.run();
  m.param().set("z0","0.30001[mm]");m.param().set("d0","0.2[mm]");
  c.variable().create("vf");var v=c.variable("vf");
  v.set("chi","(z-z0-d0)/d0");v.set("Bliq","flc2hs(z-z0-d0,d0)");
  v.set("Bpp","if(abs(chi)<1,-3.75*chi*(1-chi^2)/d0^2,0[1/m^2])");
  c.physics().create("liq","WeakFormPDE","geom1");var lp=c.physics("liq");
  lp.field("dimensionless").field("aL");lp.field("dimensionless").component(new String[]{"aL","bL","cL"});
  lp.prop("ShapeProperty").set("order",1);
  lp.feature("wfeq1").set("weak",new String[]{"0","0","0"});
  String weak="-Bpp*Bliq*test(aL)";
  for(String a:new String[]{"aL","bL","cL"}){
   for(String r:new String[]{"x","y","z"}){
    String dr=a+r;
    weak+="-d(Bliq*"+a+","+r+")*(Bliq*test("+dr+")+d(Bliq,"+r+")*test("+a+"))-0.001*(1-Bliq)^2*"+dr+"*test("+dr+")";
   }
  }
  c.common().create("mom","WeakContribution");var mo=c.common("mom");mo.selection().all();
  mo.set("weakExpression",weak);mo.set("integrationOrder","6");
  m.study().create("std1");m.study("std1").create("stat","Stationary");
  for(String t:new String[]{"0.30001","0.347","0.39999"}){
   m.param().set("z0",t+"[mm]");m.study("std1").run();
  m.result().numerical().create("iv"+t.replace(".",""),"IntVolume");var iv=m.result().numerical("iv"+t.replace(".",""));iv.selection().all();
  iv.set("expr",new String[]{"Bliq^2","Bliq^2*((aL-1)^2+bL^2+cL^2)","if(z<=z0,Bliq^2*(aL^2+bL^2+cL^2),0)","Bliq^2*cL^2","d(Bliq*aL,x)^2+d(Bliq*bL,y)^2+d(Bliq*cL,z)^2"});
  m.result().numerical().create("mx"+t.replace(".",""),"MaxVolume");var mx=m.result().numerical("mx"+t.replace(".",""));mx.selection().all();
  mx.set("expr",new String[]{"abs(Bliq*(aL-1))","if(z<=z0,Bliq*sqrt(aL^2+bL^2+cL^2),0)","abs(Bliq*cL)"});
   var r=iv.getReal();System.out.println("PATCH "+t+" "+Math.sqrt(r[1][0]/r[0][0])+" "+java.util.Arrays.deepToString(r)+" "+java.util.Arrays.deepToString(mx.getReal()));
   m.save("patch"+t+".mph");
  }
  m.save("result.mph");System.out.println("READ_DONE");
 }
}
