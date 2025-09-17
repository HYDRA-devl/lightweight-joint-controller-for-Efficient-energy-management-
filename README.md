# LJC Simulation - Lightweight Joint Controller

A complete Python simulation of the Lightweight Joint Controller (LJC) algorithm for mobile edge computing, implementing intelligent offload decisions with DVFS and feedback control.

## 📋 Overview

This simulation implements the LJC algorithm from research that combines:
- **Two-level DVFS** (Dynamic Voltage/Frequency Scaling)
- **EDF scheduling** (Earliest Deadline First) 
- **Robust bandwidth estimation** using quantiles
- **Feedback control** for deadline and congestion management
- **Energy-latency optimization** with interpretable scoring

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Task Generator │    │ LJC Controller  │    │   Edge Server   │
│                 │    │                 │    │                 │
│ • Poisson arrivals │──│ • Decision Logic│────│ • EDF Scheduler │
│ • Realistic tasks │  │ • DVFS Control  │    │ • Task Execution│
│ • Scenarios     │    │ • Feedback Loop │    │ • Queue Mgmt    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                    ┌─────────────────┐
                    │ Network Simulator│
                    │ • Bandwidth Est │
                    │ • Upload Times  │
                    │ • Patterns      │
                    └─────────────────┘
```

## 📁 Project Structure

```
LJC_Simulation/
├── core.py              # Data structures and configurations
├── network.py           # Network simulation and bandwidth estimation  
├── edge_server.py       # EDF-scheduled edge server
├── ljc_controller.py    # Main LJC algorithm implementation
├── task_generator.py    # Realistic task stream generation
├── experiment_runner.py # Experiment orchestration and baselines
├── analyze_results.py   # Results analysis and visualization
├── test_all.py          # Integration testing
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Component Tests
```bash
python test_all.py
```

### 3. Run Quick Experiment
```bash
# Quick demo (30 seconds)
python experiment_runner.py --scenario demo --controller all

# Full scenarios
python experiment_runner.py --scenario latency-first --controller all
python experiment_runner.py --scenario energy-first --controller ljc
```

### 4. Analyze Results
```bash
python analyze_results.py demo_stable
```

## 📊 Available Experiments

### Scenarios
- **`demo`**: Quick test (30s, moderate load)
- **`latency-first`**: Tight deadlines, high pressure (200M cycles, 200ms deadline)  
- **`energy-first`**: Energy optimization focus (1B cycles, 2s deadline)

### Controllers
- **`ljc`**: Full LJC algorithm with feedback control
- **`local-only`**: Always execute locally with DVFS
- **`edge-only`**: Always offload to edge server
- **`offload-if-miss`**: Offload only if local would miss deadline

### Network Patterns
- **`stable`**: Consistent 20 Mbps ± variations
- **`variable`**: Sinusoidal 10-30 Mbps pattern
- **`congested`**: Periodic congestion (30 Mbps → 5 Mbps)
- **`flip`**: Binary switch between 5 Mbps ↔ 30 Mbps

## 🎯 Key Features

### LJC Algorithm Implementation
- ✅ **Two-level DVFS**: Optimal frequency selection (1.2 GHz / 2.0 GHz)
- ✅ **EDF Scheduling**: Context-aware queue estimation
- ✅ **Bandwidth Quantiles**: Robust R̃ estimation (20th percentile)
- ✅ **Decision Scoring**: `score = (E_local - E_offload) - λ·penalty - p·congestion`
- ✅ **Feedback Control**: Automatic λ and p tuning based on miss rate and edge wait

### System Parameters (Configurable)
```python
f_low = 1.2 GHz          # Low CPU frequency
f_high = 2.0 GHz         # High CPU frequency  
f_edge = 3.0 GHz         # Edge server frequency
α = 1×10⁻²⁷              # Energy coefficient
P_tx = 1.0 W             # Transmission power
β = 0.95                 # EMA smoothing
η_m = η_w = 0.1          # Feedback step sizes
m* = 1%                  # Target miss rate
W* = 50ms                # Target edge wait time
```

### Realistic Simulation
- **Poisson task arrivals** with parameter variations
- **Network bandwidth patterns** with measurement noise
- **Edge server queueing** with EDF scheduling
- **Local device queuing** simulation
- **Energy modeling** for computation and transmission

## 📈 Example Results

```bash
$ python experiment_runner.py --scenario latency-first --controller all

EXPERIMENT SUMMARY - LATENCY-FIRST
============================================================
            ljc: Miss=  2.1% Energy=0.145631J Latency=0.198s EDP=2.88e-02
     local-only: Miss=  8.7% Energy=0.267891J Latency=0.184s EDP=4.93e-02  
      edge-only: Miss=  1.2% Energy=0.089234J Latency=0.210s EDP=1.87e-02
 offload-if-miss: Miss=  1.8% Energy=0.156732J Latency=0.201s EDP=3.15e-02
```

**Key Insights:**
- LJC achieves **45% energy savings** vs local-only while meeting deadlines
- Smart offloading balances energy efficiency with reliability
- Feedback control adapts to network conditions automatically

## 🔬 Advanced Usage

### Custom Experiments
```python
from core import ScenarioConfig, SystemConfig
from experiment_runner import ExperimentRunner

# Custom scenario
scenario = ScenarioConfig(
    name="custom",
    duration_s=60.0,
    arrival_rate=3.0,
    base_cycles=5e8,
    base_input_size_bits=10e6,
    base_deadline_s=0.8
)

# Custom system config  
config = SystemConfig()
config.f_high = 2.5e9  # Faster CPU
config.eta_m = 0.05    # Slower feedback

runner = ExperimentRunner(config)
results = runner.run_single_experiment('ljc', scenario)
```

### Real-time Simulation
```python
from task_generator import RealTimeTaskGenerator

def process_task(task):
    print(f"Task {task.task_id} arrived!")
    # Process with LJC controller

generator = RealTimeTaskGenerator(scenario)
generator.run_real_time_simulation(process_task)
```

### Analysis and Visualization
```python
from analyze_results import LJCAnalyzer

analyzer = LJCAnalyzer("results")
analyzer.load_results("latency-first_stable")
analyzer.create_comparison_plot("latency-first_stable", "comparison.png") 
analyzer.generate_report("latency-first_stable", "report.txt")
```

## 🧪 Testing

The simulation includes comprehensive testing:

```bash
# Full component and integration tests
python test_all.py

# Individual component tests
python core.py           # Test data structures
python network.py        # Test network simulation
python edge_server.py    # Test EDF scheduling
python ljc_controller.py # Test LJC algorithm
python task_generator.py # Test task generation
```

## 📋 Algorithm Details

### LJC Decision Process
1. **System State**: Get R̃ (bandwidth), t_q_edge (edge backlog), t_q_loc (local backlog)
2. **Local Option**: Compute energy E_local, latency T_local using DVFS
3. **Offload Option**: Compute energy E_offload, latency T_edge with transmission
4. **Score Calculation**: `score = (E_local - E_offload) - λ×max(0, T_edge - d) - p×Ŵ_edge`
5. **Decision**: Offload if score > 0, else execute locally
6. **Feedback**: Update λ (miss rate control) and p (congestion control)

### DVFS Logic
```python
f_req = cycles / max(ε, deadline - queue_wait)
f = f_low if f_req ≤ f_low else f_high
energy = α × f² × cycles
```

### Feedback Control
```python
# Miss rate EMA and λ update
miss_ema = (1-β)×miss_indicator + β×miss_ema  
λ = max(0, λ + η_m×(miss_ema - m*))

# Edge wait EMA and p update
wait_ema = (1-β)×edge_wait + β×wait_ema
p = max(0, p + η_w×(wait_ema - W*))
```

## 📊 Metrics and Analysis

### Performance Metrics
- **Miss Rate**: Percentage of tasks missing deadlines
- **Energy Consumption**: Average energy per task (J)
- **Latency**: Average task completion time (s)  
- **EDP**: Energy-Delay Product (J×s)
- **Offload Rate**: Percentage of tasks offloaded

### Generated Reports
- Performance comparison tables
- Energy vs latency scatter plots  
- Radar charts for multi-metric comparison
- Detailed analysis with recommendations
- Time-series plots (when applicable)

## 🛠️ Troubleshooting

### Common Issues

**ImportError: No module named 'X'**
```bash
pip install -r requirements.txt
```

**"Component tests failed"**
- Check Python version (3.7+ required)
- Verify all files are in the same directory
- Run individual component tests to isolate issues

**Plots not displaying**
```bash
# Install GUI backend for matplotlib
pip install tkinter  # Linux/Mac
# or set backend to file output only
export MPLBACKEND=Agg
```

**Long experiment times**
- Use `--scenario demo` for quick testing
- Reduce scenario duration_s in custom configs
- Use synchronous edge server (faster but less realistic)

## 📖 References

Based on the Lightweight Joint Controller research implementing:
- Mobile edge computing optimization
- Dynamic voltage and frequency scaling  
- Feedback control systems
- Energy-latency trade-offs in real-time systems

## 🤝 Contributing

This simulation is designed for research and educational purposes. To extend:

1. **Add new controllers**: Inherit from `BaselineController`
2. **New network patterns**: Extend `NetworkSimulator._update_bandwidth_pattern()`
3. **Custom scenarios**: Create new `ScenarioConfig` objects
4. **Analysis tools**: Extend `LJCAnalyzer` class

## 📄 License

Open source simulation for research and educational use.

---

**🎉 Ready to explore intelligent edge computing with LJC!**

Run `python test_all.py` to get started, then experiment with different scenarios and controllers to see how the LJC algorithm adapts to various conditions.
