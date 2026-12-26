import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.Arrays;
public class Build {
 public static void main(String[] args)throws Exception{
 Model m=ModelUtil.create("LP");m.component().create("comp1",true);var c=m.component("comp1");
 c.geom().create("geom1",3);var g=c.geom("geom1");g.lengthUnit("mm");g.create("b","Block");g.run();
 for(String k:new String[]{"PrescribedMeshVelocity","PrescribedNormalMeshVelocity","Symmetry","DeformingDomain"}){
 try{c.common().create("df"+k,k);var f=c.common("df"+k);System.out.println("TEST "+k+" "+Arrays.toString(f.properties()));c.common().remove("df"+k);}
 catch(Exception ex){System.out.println("FAIL "+k+" "+ex.getMessage());}}
 c.physics().create("liq","WeakFormPDE","geom1");var lp=c.physics("liq");
 System.out.println("TAGS "+Arrays.toString(lp.feature().tags()));
 System.out.println("PROP "+Arrays.toString(lp.prop("ShapeProperty").properties()));
 for(String id:lp.feature().tags())System.out.println(id+" "+Arrays.toString(lp.feature(id).properties()));
 lp.field("dimensionless").field("aL");lp.field("dimensionless").component(new String[]{"aL","bL","cL","pL"});
 lp.create("dir","DirichletBoundary",2);System.out.println("DIR "+Arrays.toString(lp.feature("dir").properties()));
 lp.feature("wfeq1").set("weak",new String[]{"-aL*test(aL)","-bL*test(bL)","-cL*test(cL)","-pL*test(pL)"});
 m.study().create("std1");m.study("std1").create("time","Transient");m.study("std1").createAutoSequences("sol");
 System.out.println("VARS "+Arrays.toString(m.sol("sol1").feature("v1").feature().tags()));
 m.save("result.mph");
 }
}
