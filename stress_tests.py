#!/usr/bin/env python3
"""
Custom stress test scenarios for LJC research
"""

from core import ScenarioConfig
from experiment_runner import ExperimentRunner

# High pressure scenarios
STRESS_SCENARIOS = {
    "extreme-latency": ScenarioConfig(
        name="extreme-latency",
        duration_s=60.0,
        arrival_rate=5.0,          # Very high arrival rate
        base_cycles=3.0e8,         # 300M cycles
        base_input_size_bits=6e6,  # 6 Mbits
        base_deadline_s=0.15,      # Very tight: 150ms
        cycles_variation=0.2,
        deadline_variation=0.1
    ),
    
    "mixed-workload": ScenarioConfig(
        name="mixed-workload", 
        duration_s=90.0,
        arrival_rate=3.0,
        base_cycles=5.0e8,         # Large tasks
        base_input_size_bits=10e6, # 10 Mbits
        base_deadline_s=0.8,       # Mixed deadlines
        cycles_variation=0.4,      # High variation
        deadline_variation=0.3
    ),
    
    "burst-traffic": ScenarioConfig(
        name="burst-traffic",
        duration_s=45.0,
        arrival_rate=8.0,          # Burst arrivals
        base_cycles=1.5e8,
        base_input_size_bits=3e6,
        base_deadline_s=0.25,
        cycles_variation=0.15,
        deadline_variation=0.05
    )
}

def run_stress_tests():
    runner = ExperimentRunner()
    
    for scenario_name, scenario in STRESS_SCENARIOS.items():
        print(f"\nRunning stress test: {scenario_name}")
        
        # Test LJC under stress
        result = runner.run_single_experiment('ljc', scenario, 'stable', seed=42)
        
        print(f"  Miss rate: {result['miss_rate']:.1%}")
        print(f"  Offload rate: {result['offload_rate']:.1%}")
        print(f"  Avg energy: {result['avg_energy_j']:.6f} J")
        print(f"  Avg latency: {result['avg_latency_s']:.3f} s")

if __name__ == '__main__':
    run_stress_tests()
