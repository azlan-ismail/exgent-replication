package example
import tcof._
import tcof.traits.map2d.Position
object ExternalProbe {
 def main(args:Array[String]):Unit={
  println("case,nfire,nambulance,history,costs,assignments,utility")
  for(c<-0 until 18; good<-List(true,false)) {
   val s=new TestScenario;s.init()
   val nf=2+c%3;val na=(c/3)%3
   val units=(0 until nf).map(i=>new s.FireBrigade(i))++(0 until na).map(i=>new s.AmbulanceTeam(i))
   s.components=units
   val starts=units.indices.map(i=>{val n=s.map.addNode(Position(i,0));n.status=new MapNodeStatus(MapNodeKind.Road,false,0);n})
   val targets=(0 until 2).map(i=>{val n=s.map.addNode(Position(i,10));n.status=new MapNodeStatus(MapNodeKind.Building,true,0);n})
   val costs=units.indices.map(i=>(0 until 2).map(b=>if(c%4==0 && i==0 && b==0) -1 else 1+(c*7+i*3+b*5)%12))
   for(i<-units.indices;b<-0 until 2 if costs(i)(b)>0)s.map.addDirectedEdge(starts(i),targets(b),costs(i)(b))
   units.zip(starts).foreach{case(u,n)=>u.mapPosition=n}
   s.noOfStatusMsgToBeReceived=3;s.noOfStatusMsgReceived=if(good)3 else 0
   for(t<-0 until 4001)s.step(t)
   s.rootEnsemble.init();while(s.rootEnsemble.solve()){};s.rootEnsemble.commit()
   val assignment=Array.fill(units.size)(-1)
   for(team<-s.rootEnsemble.instance.fireFightingTeams.selectedMembers;u<-team.allMembers.selectedMembers){val i=units.indexOf(u);require(assignment(i)== -1);assignment(i)=targets.indexOf(team.building)}
   println(List(c,nf,na,if(good)"success" else "failure",costs.map(_.mkString(":" )).mkString(";"),assignment.mkString(";"),s.rootEnsemble.instance.solutionUtility).mkString(","))
  }
 }
}
