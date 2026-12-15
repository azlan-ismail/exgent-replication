package smarthome.scenario
import tcof._
import scala.collection.mutable
import scala.io.Source
import SmartHomeScenario.HeaterStatic.HeaterMirror._
object HomeProbe {
 var gridStep:Double=0.0
 class Env(val n:Int,val window:Int) extends SmartHomePorts {
  var temp=Array.fill(n)(16.0);var occ=Array.fill(n)(true);val power=Array.fill(n)(0.0)
  val hist=Array.fill(n)(mutable.Queue.empty[Boolean])
  def read(id:Int)=temp(id);def occupied(id:Int)=occ(id)
  def record(id:Int,v:Boolean):Unit={hist(id).enqueue(v);while(hist(id).size>window)hist(id).dequeue()}
  def probabilityOfTrue(id:Int)=hist(id).count(identity).toDouble/hist(id).size
  def setPower(id:Int,p:Double):Unit={power(id)=p}
 }
 class Harness(val n:Int,val window:Int){
  val env=new Env(n,window);val model=new SmartHomeScenario(env)
  val heaters=(0 until n).map(i=>new model.Heater(i));val controller=new model.Controller
  model.components=heaters:+controller;model.init()
  def step(caseId:String,t:Int,noise:Option[Array[Double]],uniform:Option[Array[Double]]):Unit={
   model.step(t)
   val before=heaters.map(_.heaterState.id).mkString(";");val temps=env.temp.mkString(";")
   // All sensing precedes controller selection; component constraints are posted by solve AFTER selection.
   heaters.foreach(_.init());val sensed=(0 until n).map(i=>env.probabilityOfTrue(i)>.5).map(if(_)1 else 0).mkString(";")
   controller.init();while(controller.solve()){};controller.commit()
   val chosen=controller.heatingBudget.instance.teams.selectedMembers.flatMap(_.heaters.selectedMembers).map(_.roomId).toSeq.sorted
   heaters.foreach(h=>{var found=false;while(h.solve()){found=true};require(found);h.commit()})
   val states=heaters.map(_.heaterState.id).mkString(";")
   if(noise.isDefined){for(i<-0 until n){env.temp(i)+= -.08*(env.temp(i)-5)+2.5*env.power(i)+noise.get(i);if(gridStep>0){val clipped=math.max(6,math.min(36,env.temp(i)));env.temp(i)=6+gridStep*math.floor((clipped-6)/gridStep+.5)};env.occ(i)=if(env.occ(i))uniform.get(i)>=.08 else uniform.get(i)<.25}}
   println(List(caseId,t.toString,window.toString,temps,sensed,before,chosen.mkString(";"),states,env.power.mkString(";"),env.temp.mkString(";")).mkString(","))
  }
 }
 def main(args:Array[String]):Unit={
  if(args.length>2)gridStep=args(2).toDouble
  println("case,period,window,temperature_before,occupied_estimate,mirror_before,selected,mirror_after,power,temperature_after")
  var last="";var harness:Harness=null
  for(line<-Source.fromFile(args(0)).getLines().drop(1)){
   val c=line.split(",",-1);val caseId=c(0);val t=c(1).toInt;val n=c(2).toInt;val win=c(3).toInt
   if(caseId!=last){harness=new Harness(n,win);last=caseId}
   if(args(1)=="controlled"){
    harness.env.temp=c(4).split(";").map(_.toDouble);harness.env.occ=c(5).split(";").map(_=="1")
    if(c(6).nonEmpty)harness.heaters.zip(c(6).split(";")).foreach{case(h,m)=>h.heaterState=SmartHomeScenario.HeaterStatic.HeaterMirror(m.toInt)}
    harness.step(caseId,t,None,None)
   }else harness.step(caseId,t,Some(c(4).split(";").map(_.toDouble)),Some(c(5).split(";").map(_.toDouble)))
  }
 }
}
