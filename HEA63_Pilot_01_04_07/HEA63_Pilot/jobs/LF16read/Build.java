import com.comsol.model.*;
import com.comsol.model.util.*;
public class Build {
 public static void main(String[] args)throws Exception{
 Model m=ModelUtil.loadCopy("Read","../LF16/Build_FS.mph");
 System.out.println("TIMES "+java.util.Arrays.toString(m.sol("sol1").getPVals()));
 for(String k:new String[]{"MinVolume","MaxVolume","IntVolume"}){
 m.result().numerical().create("v"+k,k);var r=m.result().numerical("v"+k);r.selection().all();
 r.set("expr",new String[]{"T","speedL","flM","gA","p","2*gA","2*rhoM*hb","2"});
 int i=0;for(double[] t:r.getReal())System.out.println(k+(i++)+" "+java.util.Arrays.toString(t));}
 m.save("result.mph");System.out.println("READ_DONE");
 }
}
