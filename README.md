# AI Inference Server Monitor

An IoT course project that monitors an emulated AI inference server. Three
emulators communicate through MQTT with a central Data Manager. The manager
classifies readings as INFO, WARNING, or ALARM, stores data in SQLite, controls
the cooling relay, and publishes processed status for a PyQt5 GUI.

## Architecture and rubric mapping

```text
emulators/  → three required emulator types
manager/    → Data Manager, processing, and database access
gui/        → main monitoring GUI
data/       → local SQLite database
demo/       → presentation convenience only
common/     → shared MQTT and configuration helpers
```

```text
AI Server Emulator ─────┐
Emergency Emulator ─────┼──> MQTT ──> Data Manager ──> SQLite
                        │                 │
Cooling Relay <─────────┘                 ├──> processed status ──> GUI
          command/status                  └──> alarms / relay command
```

The Data Manager is the source of truth. It validates metrics, applies
thresholds, latches emergency state, decides the cooling command, and writes
to SQLite. The GUI only displays processed status and relay feedback.

## Project structure

```text
final_project_iot/
├── common/
│   ├── config.py
│   └── mqtt_helper.py
├── emulators/
│   ├── ai_server_emulator.py
│   ├── emergency_button_emulator.py
│   └── cooling_relay_emulator.py
├── manager/
│   ├── data_manager.py
│   ├── core_logic.py
│   └── database.py
├── gui/
│   ├── main_gui.py
│   └── styles.py
├── demo/
│   └── unified_demo.py
├── data/
│   └── monitoring.db
├── README.md
└── requirements.txt
```

## Three emulators

- `emulators/ai_server_emulator.py` publishes fixed NORMAL, WARNING, and
  CRITICAL server metrics.
- `emulators/emergency_button_emulator.py` publishes emergency stop and reset
  events.
- `emulators/cooling_relay_emulator.py` receives ON/OFF commands and publishes
  the actual relay state.

## MQTT topics

Broker: `broker.hivemq.com:1883`

The prefix and all topics are defined in `common/config.py`.

| Topic suffix | Flow | Purpose |
|---|---|---|
| `/metrics` | AI emulator → manager | Complete metric snapshot |
| `/emergency` | Emergency emulator → manager | Stop or reset event |
| `/cooling/set` | Manager → relay | Requested ON/OFF state |
| `/cooling/status` | Relay → manager and GUI | Actual relay state |
| `/status` | Manager → GUI | Processed metrics and overall status |
| `/alarm` | Manager → GUI | Warning, alarm, or emergency event |

## Processing, thresholds, and cooling

| Metric | WARNING from | ALARM from |
|---|---:|---:|
| GPU utilization | 80% | 95% |
| GPU temperature | 70°C | 80°C |
| VRAM usage | 80% | 90% |
| Inference latency | 500 ms | 1000 ms |

Any ALARM metric makes the overall state ALARM. Otherwise, any WARNING metric
makes it WARNING; all other snapshots are INFO. Cooling turns ON at 80°C or
higher, stays unchanged between 72°C and 80°C, and turns OFF at 72°C or lower.

## SQLite and GUI

The Data Manager automatically creates `data/monitoring.db`. The `readings`
table stores complete metric snapshots and overall status. The `events` table
stores status changes, emergencies, relay commands, and relay feedback.

`gui/main_gui.py` displays the processed metrics, INFO/WARNING/ALARM state,
cooling state, emergency state, and recent events. It does not calculate
thresholds itself.

## Setup

An internet connection is required for the public MQTT broker.

```bash
source .venv/bin/activate
```

For a fresh environment, install the dependencies from `requirements.txt`.

## Run the standalone components

From the project root, open five terminals, activate `.venv` in each, and run:

```bash
# Terminal 1: Data Manager and SQLite writer
python -m manager.data_manager

# Terminal 2: cooling actuator emulator
python -m emulators.cooling_relay_emulator

# Terminal 3: main GUI
python -m gui.main_gui

# Terminal 4: server metrics emulator
python -m emulators.ai_server_emulator

# Terminal 5: emergency input emulator
python -m emulators.emergency_button_emulator
```

## Run the unified demo

Do not run the standalone components at the same time. From the project root:

```bash
python -m demo.unified_demo
```

This one-window presentation still uses separate MQTT manager, relay, and
display/control clients. It is only a convenient presentation layer.

## Deterministic presentation sequence

1. **NORMAL**: 45% GPU, 62°C, 55% VRAM, 180 ms → INFO, cooling OFF.
2. **WARNING**: 85% GPU, 76°C, 84% VRAM, 650 ms → WARNING.
3. **CRITICAL**: 99% GPU, 88°C, 96% VRAM, 1400 ms → ALARM, cooling ON.
4. Return to **WARNING** → cooling remains ON because of hysteresis.
5. Return to **NORMAL** → INFO, cooling turns OFF.
6. Press **EMERGENCY STOP** → emergency ACTIVE, overall ALARM.
7. Press **RESET EMERGENCY** → emergency CLEAR, latest metric state restored.

Each mode publishes immediately and then every three seconds.

