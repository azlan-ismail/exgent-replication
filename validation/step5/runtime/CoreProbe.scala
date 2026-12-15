package tcof
import scala.io.Source
object CoreProbe {
 class Agent(val id: Int, var score: Int, val eligible: Boolean) extends Component { var active=false }
 class Team(as: Vector[Agent]) extends Ensemble {
  val members=role("members",new RoleMembersStatic(as))
  membership { members.all(a=>a.eligible) && members.cardinality >= 2 && members.cardinality <= 3 }
  utility { members.sum(a=>a.score) }
  actuation { members.selectedMembers.foreach(_.active=true) }
 }
 class Group(as: Vector[Agent]) extends RootEnsemble {val teams=ensembles("teams",Vector(new Team(as)))}
 def solve(as: Vector[Agent]): Vector[Int] = {
  val anchor=new RootEnsembleAnchor(()=>new Group(as));anchor.init()
  var found=false
  while(anchor.solve()) {found=true}
  require(found,"root must admit the empty team set")
  val chosen=anchor.instance.teams.selectedMembers.toVector.flatMap(_.members.selectedMembers).map(_.id).sorted
  anchor.commit(); chosen
 }
 def main(args: Array[String]): Unit = {
  println("id,selected,active")
  for(line<-Source.fromFile(args(0)).getLines().drop(1)) {
   val cells=line.split(",",-1); val scores=cells(1).split(";").map(_.toInt); val flags=cells(2).split(";").map(_=="1")
   val as=scores.indices.map(i=>new Agent(i,scores(i),flags(i))).toVector
   val chosen=solve(as)
   println(cells(0)+","+chosen.mkString(";")+","+as.filter(_.active).map(_.id).mkString(";"))
  }
  val as=Vector(new Agent(0,4,true),new Agent(1,3,true),new Agent(2,2,true),new Agent(3,1,true))
  val first=solve(as); println("persistence_first,"+first.mkString(";")+","+as.filter(_.active).map(_.id).mkString(";"))
  as(0).score=1;as(3).score=4
  val second=solve(as); println("persistence_second,"+second.mkString(";")+","+as.filter(_.active).map(_.id).mkString(";"))
 }
}

