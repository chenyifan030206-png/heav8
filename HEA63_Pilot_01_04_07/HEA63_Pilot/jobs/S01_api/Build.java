import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.Arrays;
public class Build {
 public static void main(String[] args)throws Exception{
 Model m=ModelUtil.loadCopy("Read","../GEO_B01_nominal_base/result.mph");
 var c=m.component("comp1"); var g=c.geom("geom1");
 var h=c.physics("ht");
 for(String tag:h.feature().tags())System.out.println(tag+" "+h.feature(tag).getType()+" "+Arrays.toString(h.feature(tag).properties()));
 System.out.println("geom "+g.getNDomains()+" "+g.getNBoundaries()+" "+Arrays.toString(g.getAdj(2,0,1))+" "+Arrays.toString(g.getAdj(2,3,1)));
 System.out.println(Arrays.toString(c.selection("geom1_plate_dom").entities()));
 System.out.println(Arrays.toString(g.getVertexCoord()[0]).substring(0,80));
 System.out.println("mesh "+Arrays.toString(c.mesh().tags()));
 m.save("result.mph");
 }
}
