import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.Arrays;
public class Build {
 public static void main(String[] args)throws Exception{
 Model m=ModelUtil.loadCopy("Read","../S00/result.mph");
 System.out.println(Arrays.toString(m.result().numerical("av").selection().entities()));
 System.out.println(Arrays.toString(m.result().numerical("av").getStringArray("unit")));
 System.out.println(Arrays.toString(m.sol("sol1").getPVals()));
 System.out.println(Arrays.deepToString(m.result().numerical("av").getReal()));
 System.out.println("HT "+ModelUtil.hasProduct("HEATTRANSFER"));
 m.save("result.mph");
 var h=m.component("c").physics("ht");
 for(String type:new String[]{"BoundaryHeatSource","HeatFluxBoundary","Solid","HeatSource"}){
 try{String tag="test"+type;h.create(tag,type,type.contains("Bound")?2:3);
 System.out.println(type+" "+Arrays.toString(h.feature(tag).properties()));}catch(Exception e){System.out.println(e);}
 }
 System.out.println(Arrays.toString(h.prop("ShapeProperty").properties()));
 }
}
