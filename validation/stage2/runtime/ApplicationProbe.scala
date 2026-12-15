package tcof
import rcrs._
import rcrs.comm._
import rcrs.scenario.ProtectScenario
import rcrs.traits.map2d.RCRSMapStatic
import rescuecore2.standard.entities.{FireBrigade => FB, FireStation => FS, _}
import rescuecore2.standard.messages.AKSpeak
import rescuecore2.worldmodel.{EntityID,ChangeSet}
import rescuecore2.messages.Command
import tcof.traits.map2d.Position
import scala.collection.mutable.ArrayBuffer
object ApplicationProbe {
 case class Packet(sender:Int,time:Int,channel:Int,bytes:Array[Byte])
 val packets=ArrayBuffer.empty[Packet]
 def config0 = {val c=new rescuecore2.config.Config();c.setValue("fire.tank.maximum","100");c.setValue("fire.extinguish.max-distance","500000");c.setValue("fire.extinguish.max-sum","10");c}
 def world(n:Int):StandardWorldModel={
  val w=new StandardWorldModel()
  val a=new FS(new EntityID(1));a.setX(0);a.setY(0);a.setEdges(new java.util.ArrayList[Edge]());a.setFieryness(0);w.addEntity(a)
  val f=new Building(new EntityID(2));f.setX(1000);f.setY(0);f.setEdges(new java.util.ArrayList[Edge]());f.setFieryness(1);f.setTemperature(100);f.setBrokenness(0);w.addEntity(f)
  val refuge=new Refuge(new EntityID(3));refuge.setX(0);refuge.setY(0);refuge.setEdges(new java.util.ArrayList[Edge]());refuge.setFieryness(0);w.addEntity(refuge)
  for(i<-0 until n){val b=new FB(new EntityID(100+i));b.setPosition(new EntityID(1));b.setX(i*10000);b.setY(0);b.setWater(100);w.addEntity(b)}
  w
 }
 class Station(val w:StandardWorldModel) extends ScalaAgent {
  type AgentEntityType=StandardEntity
  override def model=w;override def me=w.getEntity(new EntityID(1));override def getID=me.getID
  override def config=config0;override def location=me.asInstanceOf[Area]
  protected def getRequestedEntityURNs=List(StandardEntityURN.FIRE_STATION)
  override def sendSpeak(t:Int,c:Int,b:Array[Byte]):Unit={packets+=Packet(1,t,c,b)}
 }
 class Brigade(val w:StandardWorldModel,val id:Int) extends FireBrigadeAgent {
  val actions=ArrayBuffer.empty[String]
  override def model=w;override def me=w.getEntity(new EntityID(id)).asInstanceOf[FB];override def getID=me.getID
  override def config=config0;override def location=w.getEntity(me.getPosition).asInstanceOf[Area]
  override def sendSpeak(t:Int,c:Int,b:Array[Byte]):Unit={packets+=Packet(id,t,c,b)}
  override def sendExtinguish(t:Int,target:EntityID,water:Int):Unit={actions+=s"extinguish:${target.getValue}:$water"}
  override def sendRest(t:Int):Unit={actions+="rest"}
  override def sendMove(t:Int,path:List[EntityID]):Unit={actions+="move:"+path.map(_.getValue).mkString(";")}
 }
 def run(n:Int,delay:Int,drop:Boolean,empty:Boolean,mask:Int = -1):Unit={
  packets.clear()
  val station=new Station(world(n));val ss=new ProtectScenario(station)
  val sc=new ss.FireStation(new EntityID(1));val mirrors=(0 until n).map(i=>new ss.FireBrigade(new EntityID(100+i),Position(i*10000,0)))
  ss.components=sc+:mirrors.toList;ss.init()
  val bs=(0 until n).map(i=>new Brigade(world(n),100+i))
  if(n==4){bs(0).me.setX(90000);bs(3).me.setX(0)}
  val models=bs.map(b=>new ProtectScenario(b))
  val comps=models.zipWithIndex.map{case(m,i)=>new m.FireBrigade(new EntityID(100+i),Position(i*10000,0))}
  for(i<-0 until n){models(i).components=List(comps(i));models(i).init()}
  val name=s"n${n}_delay${delay}_drop${drop}_empty${empty}"+(if(mask>=0)s"_mask$mask" else "")
  def heard(id:Int,t:Int,channel:Int):List[Command]=packets.filter(p=>p.time+(if(channel==Constants.TO_STATION) math.max(1,delay) else delay)==t && p.channel==channel && !drop && (mask<0 || channel==Constants.TO_STATION || (Message.decode(p.bytes) match {case InitiatorToFireBrigade(receiver,_,_) => (mask & (1 << (receiver.getValue-100)))!=0; case _ => true}))).map{p=>new AKSpeak(new EntityID(p.sender),p.time,p.channel,p.bytes).asInstanceOf[Command]}.toList
  for(t<-1 to 3){
   println(s"$name,$t,station_before,,${mirrors.map(_.brigadeState.toString).mkString(";")},,")
   ss.rcrsStep(t,new ChangeSet(),heard(1,t,Constants.TO_STATION));sc.init();while(sc.solve()){}
   mirrors.foreach(b=>System.err.println(s"SNAPSHOT,$name,$t,${b.entityID.getValue},${b.brigadeState},${b.assignedFireLocation.map(_.getValue).getOrElse(-1)},${b.brigadePosition.x},${b.brigadePosition.y}"))
   sc.commit()
   val selected=sc.fireCoordination.instance.protectionTeams.selectedMembers.flatMap(_.brigades.selectedMembers).map(_.entityID.getValue).toSeq.sorted
   println(s"$name,$t,station,${selected.mkString(";")},${mirrors.map(_.brigadeState.toString).mkString(";")},,")
   for(i<-0 until n){
    if(empty){bs(i).me.setWater(0);bs(i).me.setPosition(new EntityID(3))}
    println(s"$name,$t,${100+i}_before,,${comps(i).brigadeState},${comps(i).assignedFireLocation.map(_.getValue).getOrElse(-1)},")
    val incoming=heard(100+i,t,Constants.TO_AGENTS)
    incoming.foreach{case p:AKSpeak=>System.err.println(s"RECEIVE,$name,$t,${100+i},${p.getAgentID},${p.getContent.map(x=>f"${x&255}%02x").mkString}");case _=>}
    models(i).rcrsStep(t,new ChangeSet(),incoming);comps(i).init()
    println(s"$name,$t,${100+i}_sensed,,${comps(i).brigadeState},${comps(i).assignedFireLocation.map(_.getValue).getOrElse(-1)},")
    while(comps(i).solve()){};comps(i).commit()
    println(s"$name,$t,${100+i},,${comps(i).brigadeState},${comps(i).assignedFireLocation.map(_.getValue).getOrElse(-1)},${bs(i).actions.last}")
   }
  }
  // Preserve original wire payloads and verify codec round trips for every sent message.
  packets.foreach{p=>val m=Message.decode(p.bytes);require(m!=null);require(java.util.Arrays.equals(p.bytes,Message.encode(m)));System.err.println(s"WIRE,$name,${p.time},${p.sender},${p.channel},${p.bytes.map(x=>f"${x&255}%02x").mkString},$m")}
 }
 def main(args:Array[String]):Unit={
  // Fixture omits LOS preprocessing: no tested callback uses LOS. All map population remains original.
  val fld=RCRSMapStatic.getClass.getDeclaredFields.find(_.getName.endsWith("initialized")).get;fld.setAccessible(true);fld.setBoolean(RCRSMapStatic,true)
  println("case,period,actor,selected,mirror,assigned_fire,action")
  for(n<-1 to 4;delay<-List(0,1);drop<-List(false,true))run(n,delay,drop,false)
  run(2,0,false,true)
  for(n<-1 to 4;mask<-0 until (1<<n))run(n,0,false,false,mask)
 }
}
