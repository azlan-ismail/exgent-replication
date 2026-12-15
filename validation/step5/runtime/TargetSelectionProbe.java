package exgent2;
import java.nio.file.*;
import java.util.*;
public class TargetSelectionProbe {
 static Map<String,Expr> formulas=new LinkedHashMap<>();
 static Map<String,Expr> values=new HashMap<>();
 static String normal(String s){return s.replaceAll("(?<![!<>=])=(?!=)","==").replace("&","&&").replace("|","||");}
 static Expr value(String n){if(values.containsKey(n))return values.get(n);if(!formulas.containsKey(n))throw new IllegalStateException(n);Expr v=formulas.get(n).pe(TargetSelectionProbe::value);values.put(n,v);return v;}
 public static void main(String[] args)throws Exception{
  List<String> guards=new ArrayList<>();Map<String,Expr> constants=new HashMap<>();
  for(String line:Files.readAllLines(Path.of(args[0]))){
   String l=line.trim();
   if(l.startsWith("const ")){String[] a=l.substring(l.indexOf(' ',6)+1).replace(";","").split(" = ");constants.put(a[0],Expr.parse(a[1]));}
   if(l.startsWith("formula ")){String[] a=l.substring(8,l.length()-1).split(" = ",2);formulas.put(a[0],Expr.parse(normal(a[1])));}
   if(l.endsWith("// join_ProtectionTeam"))guards.add(l.substring(7,l.indexOf(" -> ")));
  }
  if(guards.size()!=4)throw new IllegalStateException("Expected four join commands");
  System.out.println("id,joining");
  for(String line:Files.readAllLines(Path.of(args[1])).subList(1,Files.readAllLines(Path.of(args[1])).size())){
   String[] c=line.split(",",-1),states=c[2].split(";"),locs=c[3].split(";");values.clear();values.putAll(constants);
   values.put("ph",new Expr.Num(0));values.put("fire",new Expr.Num(2));
   for(int i=1;i<=4;i++){values.put("brigadeState_"+i,new Expr.Num(Integer.parseInt(states[i-1])));values.put("loc_"+i,new Expr.Num(Integer.parseInt(locs[i-1])));values.put("water_"+i,new Expr.Num(3));values.put("prog_"+i,new Expr.Num(0));}
   List<String> selected=new ArrayList<>();for(int i=0;i<4;i++){Expr e=Expr.parse(normal(guards.get(i))).pe(TargetSelectionProbe::value);if(!(e instanceof Expr.Bool))throw new IllegalStateException(e.prism());if(((Expr.Bool)e).v)selected.add(""+i);}
   System.out.println(c[0]+","+String.join(";",selected));
  }
 }
}
