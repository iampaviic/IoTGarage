# Simulator rampi

- `gate_sim.py` – Python verzija stroja stanja iz `firmware/lib/GateLogic` (ista pravila, isti testovi)
- `gate_simulator.py` – obje rampe na MQTT-u, tipke s tipkovnice (`be`, `bx`); vozilo pred rampom javlja ALPR
  servis (simulirana kamera, `garage/sim/vehicle/<gate>`)
- `test_gate_sim.py` – `pytest rampe/simulator` (iz mape SOFTWARE)
