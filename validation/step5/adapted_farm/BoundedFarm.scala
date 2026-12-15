package tcof
import tcof.InitStages.InitStages

// Investigator-authored bounded adaptation inspired by AFCEns; not upstream code.
// Environment effects are explicitly supplied by farm.json, not inferred here.
object FarmMode extends Enumeration {
  val PatrolMirror, ChargingMirror, IdleMirror = Value
}
import FarmMode._

class BoundedFarm extends Model {
  class Drone(val id: Int, var loc: Int, var battery: Int) extends Component {
    var Patrol: State = _
    var Charging: State = _
    var Idle: State = _
    var Operational: State = _
    var mode = IdleMirror
    override protected[tcof] def _init(stage: InitStages, config: Config): Unit = {
      super._init(stage, config)
      if (stage == InitStages.CreateCustomStates) {
        Patrol = State("Patrol")
        Charging = State("Charging")
        Idle = State("Idle")
        Operational = StateOr(Patrol, Charging, Idle)
      }
    }
    def lowBattery: Boolean = battery == 0
    def recharging: Boolean = mode == ChargingMirror && battery < 2
    constraints {
      Operational && (Patrol -> (mode == PatrolMirror)) &&
        (Charging <-> (lowBattery || recharging))
    }
    utility { states.sum(s => if (s == Patrol) 1 else 0) }
    actuation { syncFields() }
    def syncFields(): Unit = {
      mode = if (states.selectedMembers.exists(_ == Charging)) {
        ChargingMirror
      } else if (states.selectedMembers.exists(_ == Patrol)) {
        PatrolMirror
      } else {
        IdleMirror
      }
    }
  }
  class Station() extends Component {
    val coordination = root(new Coordination(this))
    actuation {
      for (team <- coordination.instance.teams.selectedMembers)
        for (drone <- team.drones.selectedMembers) {
          drone.mode = PatrolMirror
        }
    }
  }
  class PatrolTeam(station: Station) extends Ensemble {
    val drones = role("drones", components.select[Drone])
    membership {
      drones.all(drone => drone.mode != ChargingMirror && drone.battery > 0) &&
        drones.cardinality >= 1 && drones.cardinality <= 1
    }
    // Positive proximity utility, refined for equal-distance membership/index ties.
    utility { drones.sum(priority) }
    def priority(drone: Drone): Int = {
      val x = Vector(0, 2, 1)(drone.loc)
      val base = 100 - math.abs(2 - x)
      base * 16 + (if (drone.mode == PatrolMirror) 4 else 0) + (2 - drone.id)
    }
  }
  class Coordination(station: Station) extends RootEnsemble {
    val teams = ensembles("teams", Vector(new PatrolTeam(station)))
    membership { true }
  }
}
