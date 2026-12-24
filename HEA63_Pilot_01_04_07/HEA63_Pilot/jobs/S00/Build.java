import com.comsol.model.*;
import com.comsol.model.util.*;
// 6.3 smoke test template. No substrate or HEA results are produced here.
public class Build {
  public static void main(String[] args) throws Exception {
    Model m=ModelUtil.create("Smoke63");
    m.component().create("c",true);
    m.component("c").geom().create("g",3);
    m.component("c").geom("g").create("cube","Block");
    m.component("c").geom("g").feature("cube").set("size",new String[]{"0.01","0.01","0.01"});
    m.component("c").geom("g").run();
    m.component("c").material().create("m1","Common");
    m.component("c").material("m1").selection().all();
    m.component("c").material("m1").propertyGroup("def").set("density","8000[kg/m^3]");
    m.component("c").material("m1").propertyGroup("def").set("heatcapacity","500[J/(kg*K)]");
    m.component("c").material("m1").propertyGroup("def").set("thermalconductivity","15[W/(m*K)]");
    m.component("c").physics().create("ht","HeatTransfer","g");
    m.component("c").physics("ht").feature("init1").set("Tinit","300[K]");
    m.component("c").physics("ht").create("q1","HeatSource",3);
    m.component("c").physics("ht").feature("q1").selection().all();
    m.component("c").physics("ht").feature("q1").set("Q0","1e6[W/m^3]");
    m.component("c").mesh().create("mesh1");
    m.component("c").mesh("mesh1").autoMeshSize(5);
    m.component("c").mesh("mesh1").run();
    m.study().create("std1");
    m.study("std1").create("time","Transient");
    m.study("std1").feature("time").set("tlist","range(0,1,4)");
    m.study("std1").run();
    m.result().numerical().create("av","AvVolume");
    m.result().numerical("av").selection().all();
    m.result().numerical("av").set("expr",new String[]{"T"});
    m.result().numerical("av").set("unit",new String[]{"K"});
    double[] v=m.result().numerical("av").getReal()[0];
    double end=v[v.length-1];
    System.out.println("SMOKE63_END_K="+end);
    if(!Double.isFinite(end)||Math.abs(end-301.0)>0.01)throw new IllegalStateException("smoke check failed");
    m.save("result.mph");
  }
}
