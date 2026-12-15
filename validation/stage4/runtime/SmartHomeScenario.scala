package smarthome.scenario

// Smart-home heating scenario written in TCOF-ADL style for the ExGenT v2 evaluation
// (second case study, authored for this study; modelled on rcrs.scenario.ProtectScenario).
// Heaters in rooms are components; a controller initiates the HeatingBudget ensemble,
// which selects at most two heaters (energy budget) among occupied rooms that are not
// comfortable, preferring the coldest rooms.

import tcof._
import tcof.InitStages.InitStages
import tcof.traits.statespace.StateSpaceTrait
import tcof.traits.statistics.StatisticsTrait

object SmartHomeScenario {
  object HeaterStatic {
    object HeaterMirror extends Enumeration {
      type HeaterMirror = Value
      val HeatingMirror, EcoMirror, StandbyMirror = Value
    }
  }
}

import smarthome.scenario.SmartHomeScenario.HeaterStatic.HeaterMirror._

class SmartHomeScenario(val ports: SmartHomePorts) extends Model with StateSpaceTrait with StatisticsTrait {

  val thermometer = ports
  val motionSensor = new { def read(id: Int): Boolean = ports.occupied(id) }
  val occupancyLog = new {
    def record(id: Int, value: Boolean): Unit = ports.record(id, value)
    def probabilityOfTrue(id: Int): Double = ports.probabilityOfTrue(id)
  }
  val valve = new {
    def open(id: Int, power: Double): Unit = ports.setPower(id, power)
    def close(id: Int): Unit = ports.setPower(id, 0.0)
  }

  class Heater(val roomId: Int) extends Component {

    private var Heating: State = _
    private var Eco: State = _
    private var Standby: State = _
    private var Operational: State = _

    override def _init(stage: InitStages, config: Config): Unit = {
      super._init(stage, config)
      stage match {
        case InitStages.CreateCustomStates =>
          Heating = State
          Eco = State
          Standby = State
          Operational = StateOr(Heating, Eco, Standby)
        case _ =>
      }
    }

    // controller -> heater: budget ensemble switches heater to HeatingMirror
    // heater -> controller: current mode
    var heaterState = StandbyMirror

    sensing {
      roomTemperature = thermometer.read(roomId)
      occupancyLog.record(roomId, motionSensor.read(roomId))
    }

    constraints {
      Operational &&
        (Heating -> (heaterState == HeatingMirror && !comfortable)) &&
        (Eco <-> (!occupied && tooCold)) // frost protection when nobody is home
    }

    actuation {
      syncFields()
      setPower()
    }

    utility {
      states.sum(s => if (s == Heating) 2 else if (s == Eco) 1 else 0)
    }

    private def syncFields(): Unit = {
      heaterState = if (states.selectedMembers.exists(_ == Heating)) {
        HeatingMirror
      } else if (states.selectedMembers.exists(_ == Eco)) {
        EcoMirror
      } else {
        StandbyMirror
      }
    }

    private def setPower(): Unit = {
      heaterState match {
        case HeatingMirror => valve.open(roomId, 1.0)
        case EcoMirror => valve.open(roomId, 0.5)
        case _ => valve.close(roomId)
      }
    }

    var roomTemperature: Double = 19.0
    // StatisticsTrait: occupancy estimated from the motion-sensor time series
    private[SmartHomeScenario] def occupied: Boolean = occupancyLog.probabilityOfTrue(roomId) > 0.5
    // StateSpaceTrait: thermal model of the room (Newton cooling + heater input)
    private def tooCold: Boolean = roomTemperature < 18.0
    private[SmartHomeScenario] def comfortable: Boolean = roomTemperature >= 21.0
  }

  class Controller extends Component {
    val heatingBudget = root(new HeatingRoot(this))

    ensembleResolution {
      heatingBudget.initiate()
    }

    actuation {
      for (team <- heatingBudget.instance.teams.selectedMembers; heater <- team.heaters.selectedMembers) {
        heater.heaterState = HeatingMirror
      }
    }
  }

  class HeatingRoot(controller: Controller) extends RootEnsemble {
    val teams = ensembles("teams", List(new HeatingBudget(controller)))
  }

  class HeatingBudget(controller: Controller) extends Ensemble {
    val heaters = role("heaters", components.select[Heater])

    membership {
      heaters.all(heater => heater.occupied && !heater.comfortable &&
        SmartHomeScenario.this.components.collect { case h: Heater => h }.count(other => other.occupied && !other.comfortable &&
          (coldness(other) > coldness(heater) ||
            (coldness(other) == coldness(heater) &&
              ((other.heaterState == HeatingMirror && heater.heaterState != HeatingMirror) ||
                ((other.heaterState == HeatingMirror) == (heater.heaterState == HeatingMirror) && other.roomId < heater.roomId))))) < 2) &&
        heaters.cardinality >= 1 && heaters.cardinality <= 2
    }

    utility {
      heaters.sum(coldness)
    }

    private def coldness(heater: Heater): Int = (100 - heater.roomTemperature * 4).round.toInt
  }
}

