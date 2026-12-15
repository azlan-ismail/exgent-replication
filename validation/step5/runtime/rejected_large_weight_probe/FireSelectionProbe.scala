package tcof
import scala.io.Source
// Controlled single-team projection, not the complete RCRS application.
object FireSelectionProbe {
 class Brigade(val id:Int, val score:Int, var state:Int) extends Component
 class Team(as:Vector[Brigade]) extends Ensemble {
  val brigades=role("brigades",new RoleMembersStatic(as))
  membership { brigades.all(a=>a.state==0 || a.state==2) && brigades.cardinality>=2 && brigades.cardinality<=3 }
  // Refinement of utility ties: maximum cardinality, existing members, then index.
  // Coefficients preserve the primary integer-score objective for four agents.
  utility { brigades.sum(a=>a.score*10000+1000+(if(a.state==0)100 else 0)+(1 << (3-a.id))) }
 }
 class Group(as:Vector[Brigade]) extends RootEnsemble { val teams=ensembles("teams",Vector(new Team(as))) }
 def main(args:Array[String]):Unit={
  println("id,selected")
  for(line<-Source.fromFile(args(0)).getLines().drop(1)) {
   val c=line.split(",",-1);val scores=c(1).split(";").map(_.toInt);val states=c(2).split(";").map(_.toInt)
   val as=(0 until 4).map(i=>new Brigade(i,scores(i),states(i))).toVector
   val a=new RootEnsembleAnchor(()=>new Group(as));a.init();var found=false
   while(a.solve()){found=true};require(found)
   val chosen=a.instance.teams.selectedMembers.toVector.flatMap(_.brigades.selectedMembers).map(_.id).sorted
   println(c(0)+","+chosen.mkString(";"))
  }
 }
}
