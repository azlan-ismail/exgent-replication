package tcof
import tcof.InitStages.InitStages
object StateProbe {
 class Brigade(val empty: Boolean,val refuge: Boolean,val mirror: Boolean) extends Component {
  var protecting: State=_;var refilling: State=_;var idle: State=_;var operational: State=_
  override protected[tcof] def _init(stage: InitStages,c: Config): Unit={
   super._init(stage,c)
   if(stage==InitStages.CreateCustomStates){protecting=State("Protecting");refilling=State("Refilling");idle=State("Idle");operational=StateOr(protecting,refilling,idle)}
  }
  constraints {operational && (protecting -> mirror) && (refilling <-> (refuge || empty))}
  utility {states.sum(s=>if(s==protecting)1 else 0)}
 }
 class Heater(val occupied:Boolean,val cold:Boolean,val comfortable:Boolean,val mirror:Boolean) extends Component {
  var heating:State=_;var eco:State=_;var standby:State=_;var operational:State=_
  override protected[tcof] def _init(stage:InitStages,c:Config):Unit={
   super._init(stage,c)
   if(stage==InitStages.CreateCustomStates){heating=State("Heating");eco=State("Eco");standby=State("Standby");operational=StateOr(heating,eco,standby)}
  }
  constraints {operational && (heating -> (mirror && !comfortable)) && (eco <-> (!occupied && cold))}
  utility {states.sum(s=>if(s==heating)2 else if(s==eco)1 else 0)}
 }
 class OrderProbe extends Component {
  val events=scala.collection.mutable.ArrayBuffer.empty[String]
  sensing {events += "sensing"}
  constraints {events += "constraints";true}
  ensembleResolution {events += "ensemble_resolution"}
  actuation {events += "actuation"}
 }
 def main(args:Array[String]):Unit={
  println("empty,refuge,mirror,states,writeback")
  for(e<-Vector(false,true);r<-Vector(false,true);m<-Vector(false,true)) {
   val b=new Brigade(e,r,m);b.init();var ok=false;while(b.solve()){ok=true};require(ok)
   val selected=b.states.selectedMembers.toVector
   val names=selected.filter(s=>s==b.protecting||s==b.refilling||s==b.idle).map(_.name).sorted
   val wb=if(selected.contains(b.refilling))"Refilling" else if(selected.contains(b.protecting))"Protecting" else "Idle"
   println(s"$e,$r,$m,${names.mkString(";")},$wb")
  }
  val out=new java.io.PrintWriter(args(0))
  out.println("occupied,cold,comfortable,mirror,states,writeback")
  for(occ<-Vector(false,true);cold<-Vector(false,true);comfort<-Vector(false,true);m<-Vector(false,true)){
   val h=new Heater(occ,cold,comfort,m);h.init();var ok=false;while(h.solve()){ok=true};require(ok)
   val selected=h.states.selectedMembers.toVector
   val names=selected.filter(s=>s==h.heating||s==h.eco||s==h.standby).map(_.name).sorted
   val wb=if(selected.contains(h.heating))"Heating" else if(selected.contains(h.eco))"Eco" else "Standby"
   out.println(s"$occ,$cold,$comfort,$m,${names.mkString(";")},$wb")
  }
  out.close()
  val o=new OrderProbe;o.init();while(o.solve()){};o.commit()
  System.err.println("ORDER="+o.events.mkString(">"))
 }
}

