import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.*;
public class Build {
  // Read-only source. Write the verification copy only under the new MCP job.
  public static void main(String[] args)throws Exception{
    Model m=ModelUtil.loadCopy("Star","../S02_halo/result.mph");
    var me=m.component("comp1").mesh("mesh1");
    double[][] x=me.getVertex();int[][] e=me.getElem("tet");
    int n=x[0].length;
    double xmax=Arrays.stream(x[0]).max().getAsDouble();
    double unit=100./xmax;
    if(Math.abs(unit-1)>1e-6 && Math.abs(unit-1000)>1e-6)throw new IllegalStateException("mesh units");
    int first=Integer.MAX_VALUE,last=-1;
    for(int[] row:e)for(int u:row){first=Math.min(first,u);last=Math.max(last,u);}
    if((first!=0&&first!=1)||last-first+1!=n)throw new IllegalStateException("vertex numbering");
    double[] ts=m.sol("sol1").getPVals();
    System.out.println("TS "+Arrays.toString(ts));
    for(int z=0;z<2;z++){
      double[] a=z==0?new double[]{-11.180876619194661,-7.264281211259299,-.24690389409317773}:
                    new double[]{-12.,-7.6043934548098004,.5002037391334975};
      double best=1e100;int center=-1;
      for(int i=0;i<n;i++){
        double r=0;for(int d=0;d<3;d++)r+=Math.pow(x[d][i]*unit-a[d],2);
        if(r<best){best=r;center=i;}
      }
      System.out.println("CENTER "+z+" "+center+" "+Math.sqrt(best));
      List<int[]> star=new ArrayList<>();Set<Integer> nodes=new TreeSet<>();
      for(int k=0;k<e[0].length;k++){
        int[] t=new int[4];boolean keep=false;
        for(int j=0;j<4;j++){t[j]=e[j][k]-first;keep|=t[j]==center;}
        if(keep){star.add(t);for(int u:t)nodes.add(u);}
      }
      int count=nodes.size(),j=0;
      double[][] p=new double[3][count+star.size()];
      for(int u:nodes){
        for(int d=0;d<3;d++)p[d][j]=x[d][u]*unit;
        System.out.println("NODE "+z+" "+u+" "+p[0][j]+" "+p[1][j]+" "+p[2][j]);j++;
      }
      for(int[] t:star){
        for(int u:t)for(int d=0;d<3;d++)p[d][j]+=x[d][u]*unit/4;
        System.out.println("TET "+z+" "+Arrays.toString(t));j++;
      }
      String key="star"+z;
      m.result().numerical().create(key,"Interp");var interp=m.result().numerical(key);
      interp.set("expr",new String[]{"T","if(z<0[mm],ss_k(T),bkPilot*a_k(T))","x/1[mm]","y/1[mm]","z/1[mm]"});
      interp.setInterpolationCoordinates(p);double[][][] data=interp.getData();
      for(int i=0;i<j;i++){
        double[] series=new double[ts.length];
        for(int k=0;k<ts.length;k++){
          for(int d=0;d<3;d++)if(!(Math.abs(p[d][i]-data[d+2][k][i])<1e-5))throw new IllegalStateException("interp");
          series[k]=data[i<count?0:1][k][i];
        }
        System.out.println("SER "+z+" "+Arrays.toString(series));
      }
    }
    m.save("result.mph");
  }
}
