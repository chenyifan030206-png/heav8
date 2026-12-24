import com.comsol.model.*;
import com.comsol.model.util.*;
public class Build {
 static void check(Model m,String type,String id,String[] expr, int face){
   m.result().numerical().create(id,type);var r=m.result().numerical(id);
   if(face==0)r.selection().all();else r.selection().set(new int[]{face});
   r.set("expr",expr);double[][] q=r.getReal();
   for(int k=0;k<q.length;k++)System.out.println("DATA "+id+"_"+k+" "+java.util.Arrays.toString(q[k]));
 }
 public static void main(String[] args)throws Exception{
 Model m=ModelUtil.loadCopy("MFpartial","../MF12/Build_MF.mph");int top=m.component("comp1").physics("ht").feature("laser").selection().entities()[0];int bot=m.component("comp1").physics("ht").feature("sink").selection().entities()[0];
 System.out.println("INTERRUPTED_JOB_PARTIAL_ONLY");
 System.out.println("DATA t "+java.util.Arrays.toString(m.sol("sol1").getPVals()));
 check(m,"MaxVolume","mx",new String[]{"T","spf.U","flM","z/1[mm]"},0);
 check(m,"MinVolume","mn",new String[]{"T"},0);
 check(m,"IntVolume","vol",new String[]{"2*rhoM*hb","2*flM","2*gA","2"},0);
 check(m,"IntSurface","pow",new String[]{"2*Pabs*spot*nz","2*qFeed*nz","2*qLoss"},top);
 check(m,"IntSurface","base",new String[]{"1000[W/(m^2*K)]*(T-Tamb)"},bot);
 System.out.println("DONE MF");
  double[] t=m.sol("sol1").getPVals();
  System.out.println("TIMES "+java.util.Arrays.toString(t));
  m.result().numerical().create("evF","Eval");var n=m.result().numerical("evF");
  n.set("expr",new String[]{"x/1[mm]","y/1[mm]","z/1[mm]","T","u","v","w","flM","gA","p","X/1[mm]","Y/1[mm]","Z/1[mm]"});
  n.set("refine",1);
  double[][][] vals=n.getData();int[][] el=n.getElements();
  System.out.println("SHAPE "+vals.length+" "+vals[0].length+" "+vals[0][0].length+" "+el.length+" "+el[0].length);
  
  System.out.println("TIMECHECK "+java.util.Arrays.toString(m.result().numerical("mx").getReal()[0]));
  for(int[] row:el)System.out.println("ELEMENT "+java.util.Arrays.toString(row));
  for(int k=0;k<vals.length;k++)for(int i=0;i<vals[k].length;i++){
    var b=java.nio.ByteBuffer.allocate(vals[k][i].length*8);
    for(double v:vals[k][i])b.putDouble(v);
    System.out.println("VALUES "+k+" "+i+" "+java.util.Base64.getEncoder().encodeToString(b.array()));
  }
   m.save("result.mph"); System.out.println("READ_DONE");
 }}

