import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.Arrays;
public class Build {
  public static void main(String[] args)throws Exception{
    Model m=ModelUtil.loadCopy("Inspect","../R02_A01_onset/result.mph");
    var c=m.component("comp1");var h=c.physics("ht");
    System.out.println("T ORDER "+h.prop("ShapeProperty").getString("order_temperature"));
    for(String tag:h.feature().tags()){
      var f=h.feature(tag);
      System.out.println("HT "+tag+" "+f.getType()+" "+Arrays.deepToString(f.featureInfo("info").getInfoTable("Weak")));
    }
    System.out.println("HT ALL "+Arrays.deepToString(h.featureInfo("info").getInfoTable("Weak")));
    for(String tag:c.common().tags()){
      var f=c.common(tag);
      System.out.println("WEAK "+tag+" "+f.getString("integrationOrder")+" "+f.getString("integrationOrderExpression")+" "+f.getString("quadratureFrame"));
    }
    double[][] pts={{-11.700919943000523,-11.180876619194661,-12},{-7.646152080419227,-7.264281211259299,-7.6043934548098},{.13803975686769,-.24690389409317773,.5002037391334975}};
    var list=m.result().numerical();list.create("entrance","Interp");var n=m.result().numerical("entrance");
    n.set("expr",new String[]{"T","gBirth","dgBirth","bCPilot","bkPilot","qAddPilot","qEnvPilot","qPilot"});
    n.setInterpolationCoordinates(pts);double[][][] d=n.getData();
    double[] ts=m.sol("sol1").getPVals();
    for(int i=0;i<3;i++)for(int j=0;j<ts.length;j++){
      String row="TRACE "+i+","+ts[j];
      for(double[][] a:d)row+=","+a[j][i];
      System.out.println(row);
    }
    m.save("result.mph");
  }
}
