import com.comsol.model.*;
import com.comsol.model.util.*;
public class Build {
 public static void main(String[] args)throws Exception{
 Model m=ModelUtil.create("FlowSetup");
 m.component().create("comp1",true);var c=m.component("comp1");
 c.geom().create("geom1",3);var g=c.geom("geom1");g.lengthUnit("mm");
 g.create("b","Block");g.run();
 for(String k:new String[]{"PrescribedDeformation","DeformingDomain","PrescribedMeshDisplacement"}){
 try{c.common().create("df"+k,k);var f=c.common("df"+k);System.out.println("TEST "+k+" "+java.util.Arrays.toString(f.properties()));c.common().remove("df"+k);}
 catch(Exception e){System.out.println("TEST "+k+" "+e.getMessage());}}
 c.physics().create("spf","LaminarFlow","geom1");
 var s=c.physics("spf");
 s.create("wall2","WallBC",2);var w=s.feature("wall2");w.set("BoundaryCondition","Slip");
 System.out.println("VEL "+java.util.Arrays.toString(w.getAllowedPropertyValues("TranslationalVelocityOption")));
 c.physics().create("ht","HeatTransferInFluids","geom1");var h=c.physics("ht").feature("fluid1");
 for(String k:h.properties())if(k.startsWith("u")||k.startsWith("U"))System.out.println("HT "+k+" "+java.util.Arrays.toString(h.getAllowedPropertyValues(k)));
 c.multiphysics().create("mar1","Marangoni",2);
 System.out.println("MAR "+java.util.Arrays.toString(c.multiphysics("mar1").properties()));
 System.out.println("OK_FLOW_SETUP");
 }}

