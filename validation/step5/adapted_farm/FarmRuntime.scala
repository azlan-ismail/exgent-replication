package tcof
import FarmMode._
// Runs the actual adapted source classes against pinned TCOF; no copied controller.
object FarmRuntime {
  def main(args: Array[String]): Unit = {
    val selections = new java.io.PrintWriter(args(0))
    selections.println("m0,m1,l0,l1,b0,b1,selected")
    for (m0 <- 0 to 2; m1 <- 0 to 2; l0 <- 0 to 2; l1 <- 0 to 2; b0 <- 0 to 2; b1 <- 0 to 2) {
      val model = new BoundedFarm
      val a = new model.Drone(0,l0,b0); val b = new model.Drone(1,l1,b1)
      a.mode = FarmMode(m0); b.mode = FarmMode(m1)
      model.components = Vector(a,b)
      val station = new model.Station
      val root = station.coordination
      root.init(); var ok = false; while (root.solve()) { ok = true }; require(ok)
      val chosen = root.instance.teams.selectedMembers.toVector.flatMap(_.drones.selectedMembers).map(_.id).sorted
      root.commit(); station.commit()
      require(a.mode.id == (if(chosen.contains(0)) 0 else m0))
      require(b.mode.id == (if(chosen.contains(1)) 0 else m1))
      selections.println(s"$m0,$m1,$l0,$l1,$b0,$b1,${chosen.mkString(";")}")
    }
    selections.close()
    val states = new java.io.PrintWriter(args(1))
    states.println("mode,battery,resolved")
    for (m <- 0 to 2; energy <- 0 to 2) {
      val model = new BoundedFarm; val d = new model.Drone(0,0,energy)
      d.mode = FarmMode(m); d.init();var ok = false
      while(d.solve()){ok=true}; require(ok);d.commit()
      states.println(s"$m,$energy,${d.mode.id}")
    }
    states.close()
  }
}
