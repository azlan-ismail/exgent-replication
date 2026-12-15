package smarthome.scenario
// Explicit integration interface; no physical or occupancy assumptions hidden in the scenario.
trait SmartHomePorts {
 def read(id: Int): Double
 def occupied(id: Int): Boolean
 def record(id: Int, value: Boolean): Unit
 def probabilityOfTrue(id: Int): Double
 def setPower(id: Int, power: Double): Unit
}
