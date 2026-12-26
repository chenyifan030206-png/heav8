import com.comsol.model.*;
import com.comsol.model.util.*;
public class Build{
 public static void main(String[] args) throws Exception{
 for(String t:new String[]{"0.30001","0.347","0.39999"}){
 String tag="R"+t.replace(".","");
 Model m=ModelUtil.loadCopy(tag,"../LF09/patch"+t+".mph");
 var iv=m.result().numerical("iv"+t.replace(".",""));var mx=m.result().numerical("mx"+t.replace(".",""));
 var r=iv.getReal();System.out.println("PATCH "+t+" "+Math.sqrt(r[1][0]/r[0][0])+" "+java.util.Arrays.deepToString(r)+" "+java.util.Arrays.deepToString(mx.getReal()));
 if(t.equals("0.39999"))m.save("result.mph");ModelUtil.remove(tag);
 }
 System.out.println("READ_DONE");
 }
}
