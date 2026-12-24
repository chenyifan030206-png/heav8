import com.comsol.model.*;
import com.comsol.model.util.*;
public class Build {
 public static void main(String[] args)throws Exception{
  Model m=ModelUtil.loadCopy("Read","../MF04/result.mph");
  double[] t=m.sol("sol1").getPVals();
  System.out.println("TIMES "+java.util.Arrays.toString(t));
  m.result().numerical().create("evF","Eval");var n=m.result().numerical("evF");
  n.set("expr",new String[]{"x/1[mm]","y/1[mm]","z/1[mm]","T","u","v","w","flM","gA","p","X/1[mm]","Y/1[mm]","Z/1[mm]"});
  n.set("refine",1);
  double[][][] vals=n.getData();int[][] el=n.getElements();
  System.out.println("SHAPE "+vals.length+" "+vals[0].length+" "+vals[0][0].length+" "+el.length+" "+el[0].length);
  m.result().numerical().create("mx","MaxVolume");m.result().numerical("mx").selection().all();m.result().numerical("mx").set("expr",new String[]{"T"});
  System.out.println("TIMECHECK "+java.util.Arrays.toString(m.result().numerical("mx").getReal()[0]));
  for(int[] row:el)System.out.println("ELEMENT "+java.util.Arrays.toString(row));
  for(int k=0;k<vals.length;k++)for(int i=0;i<vals[k].length;i++){
    var b=java.nio.ByteBuffer.allocate(vals[k][i].length*8);
    for(double v:vals[k][i])b.putDouble(v);
    System.out.println("VALUES "+k+" "+i+" "+java.util.Base64.getEncoder().encodeToString(b.array()));
  }
  m.save("result.mph");System.out.println("READ_DONE");
 }
}
