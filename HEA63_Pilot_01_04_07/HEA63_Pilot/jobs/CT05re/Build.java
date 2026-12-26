import com.comsol.model.*;
import com.comsol.model.util.*;
public class Build {
 public static void main(String[] args)throws Exception{
  Model m=ModelUtil.loadCopy("Read","../CT05/result.mph");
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
  String[] tags={"pgHeat","pgSpeed","pgLiquid","pgPressure"};String[] expressions={"T","spf.U","flM","p"};
  String[] names={"Surface temperature","Surface velocity","Liquid fraction","Pressure"};
  for(int i=0;i<4;i++){
   m.result().create(tags[i],"PlotGroup3D");var pg=m.result(tags[i]);pg.label(names[i]+" / CT05");pg.set("data","dset1");
   pg.create("surf","Surface");pg.feature("surf").set("expr",expressions[i]);if(i==0)pg.feature("surf").set("colortable","ThermalLight");
   if(i==1){
    pg.create("arr","ArrowSurface");var arr=pg.feature("arr");
    arr.set("expr",new String[]{"u","v","w"});
   }
   pg.run();System.out.println("PLOT_OK "+tags[i]);
  }
  m.result().numerical().create("ivCut","IntVolume");
  var cv=m.result().numerical("ivCut");cv.selection().all();
  cv.set("expr",new String[]{"2*(1-ctVol)","2*ctMix"});
  double[][] vCut=cv.getReal();
  System.out.println("HOT_M3 "+java.util.Arrays.toString(vCut[0]));
  System.out.println("MIX_M3 "+java.util.Arrays.toString(vCut[1]));
  m.save("result.mph");System.out.println("READ_DONE");
 }
}
