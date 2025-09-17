#!/usr/bin/env python3
"""
Miss Rate Testing - Create scenarios that deliberately cause deadline violations
to test LJC's feedback control and graceful degradation
"""

from core import ScenarioConfig, SystemConfig
from experiment_runner import ExperimentRunner
import numpy as np

# Scenarios designed to cause miss rates
MISS_RATE_SCENARIOS = {
    "impossible-deadlines": ScenarioConfig(
        name="impossible-deadlines",
        duration_s=30.0,
        arrival_rate=2.0,
        base_cycles=5.0e8,         # 500M cycles - very high computational load
        base_input_size_bits=2e6,  # 2 Mbits
        base_deadline_s=0.05,      # 50ms - impossible deadline!
        cycles_variation=0.1,
        deadline_variation=0.02
    ),
    
    "overload-burst": ScenarioConfig(
        name="overload-burst", 
        duration_s=45.0,
        arrival_rate=8.0,          # High burst rate
        base_cycles=3.0e8,         # 300M cycles
        base_input_size_bits=6e6,  # 6 Mbits - large uploads
        base_deadline_s=0.15,      # 150ms - tight with large data
        cycles_variation=0.3,      # High variation
        deadline_variation=0.1
    ),
    
    "edge-bottleneck": ScenarioConfig(
        name="edge-bottleneck",
        duration_s=60.0, 
        arrival_rate=5.0,          # High load for edge server
        base_cycles=2.0e8,         # 200M cycles
        base_input_size_bits=8e6,  # 8 Mbits - causes upload delays
        base_deadline_s=0.12,      # 120ms - tight deadline
        cycles_variation=0.2,
        deadline_variation=0.05
    ),
    
    "mixed-impossible": ScenarioConfig(
        name="mixed-impossible",
        duration_s=40.0,
        arrival_rate=3.0,
        base_cycles=4.0e8,         # 400M cycles - high compute
        base_input_size_bits=10e6, # 10 Mbits - large upload
        base_deadline_s=0.08,      # 80ms - very tight
        cycles_variation=0.4,      # Very high variation (some impossible)
        deadline_variation=0.3     # Some very tight deadlines
    )
}

def test_miss_rates():
    """Test LJC under conditions that cause miss rates"""
    
    print("="*70)
    print("LJC MISS RATE TESTING - DELIBERATE DEADLINE VIOLATIONS")
    print("="*70)
    
    runner = ExperimentRunner()
    results = {}
    
    for scenario_name, scenario in MISS_RATE_SCENARIOS.items():
        print(f"\n🔥 Testing scenario: {scenario_name}")
        print(f"   Cycles: {scenario.base_cycles/1e6:.0f}M, "
              f"Input: {scenario.base_input_size_bits/8/1024:.0f}KB, "
              f"Deadline: {scenario.base_deadline_s*1000:.0f}ms")
        print("-" * 60)
        
        scenario_results = {}
        
        # Test LJC under different network conditions
        network_patterns = ['stable', 'congested', 'flip']
        
        for network in network_patterns:
            print(f"\n  Network: {network}")
            
            try:
                result = runner.run_single_experiment(
                    'ljc', scenario, network, seed=42
                )
                
                scenario_results[network] = result
                
                print(f"    ✓ Completed: {result['completed_tasks']}/{result['total_generated_tasks']} tasks")
                print(f"    📊 Miss rate: {result['miss_rate']:.1%}")
                print(f"    🔄 Offload rate: {result.get('offload_rate', 0):.1%}")
                print(f"    ⚡ Energy: {result['avg_energy_j']:.6f} J")
                print(f"    ⏱️  Latency: {result['avg_latency_s']:.3f} s")
                print(f"    🎯 Final λ: {result.get('final_lambda', 0):.3f}")
                print(f"    💰 Final p: {result.get('final_congestion_price', 0):.3f}")
                
                # Show feedback control evolution
                if result.get('final_lambda', 0) > 0:
                    print(f"    🔧 Feedback control ACTIVE: λ adapted to reduce misses")
                
            except Exception as e:
                print(f"    ❌ Failed: {e}")
                scenario_results[network] = {"error": str(e)}
        
        results[scenario_name] = scenario_results
    
    # Analysis of results
    print("\n" + "="*70)
    print("MISS RATE ANALYSIS SUMMARY")  
    print("="*70)
    
    for scenario_name, scenario_results in results.items():
        print(f"\n📊 {scenario_name.upper()}:")
        print("-" * 40)
        
        for network, result in scenario_results.items():
            if 'error' not in result:
                miss_rate = result['miss_rate']
                lambda_final = result.get('final_lambda', 0)
                
                if miss_rate > 0:
                    print(f"  {network:>10}: {miss_rate:>6.1%} miss rate, λ={lambda_final:>6.3f} 🔴")
                else:
                    print(f"  {network:>10}: {miss_rate:>6.1%} miss rate, λ={lambda_final:>6.3f} ✅")
    
    return results

def test_feedback_control_evolution():
    """Test how feedback control evolves under stress"""
    print("\n" + "="*70)
    print("FEEDBACK CONTROL EVOLUTION TESTING")
    print("="*70)
    
    # Create a custom scenario that gradually increases difficulty
    stress_scenario = ScenarioConfig(
        name="feedback-test",
        duration_s=60.0,
        arrival_rate=3.0,
        base_cycles=3.5e8,         # 350M cycles
        base_input_size_bits=5e6,  # 5 Mbits
        base_deadline_s=0.10,      # 100ms - challenging but not impossible
        cycles_variation=0.5,      # Very high variation - some will be impossible
        deadline_variation=0.4     # Some very tight deadlines
    )
    
    runner = ExperimentRunner()
    
    print(f"Running feedback control test...")
    print(f"Base: {stress_scenario.base_cycles/1e6:.0f}M cycles, "
          f"{stress_scenario.base_deadline_s*1000:.0f}ms deadline")
    print(f"Variation: ±{stress_scenario.cycles_variation*100:.0f}% cycles, "
          f"±{stress_scenario.deadline_variation*100:.0f}% deadline")
    
    result = runner.run_single_experiment('ljc', stress_scenario, 'variable', seed=42)
    
    print(f"\nFEEDBACK CONTROL RESULTS:")
    print(f"  Total tasks: {result['completed_tasks']}")
    print(f"  Miss rate: {result['miss_rate']:.1%}")
    print(f"  Final λ (deadline penalty): {result.get('final_lambda', 0):.4f}")
    print(f"  Final p (congestion price): {result.get('final_congestion_price', 0):.4f}")
    print(f"  Miss rate EMA: {result.get('final_miss_rate_ema', 0):.4f}")
    print(f"  Edge wait EMA: {result.get('final_edge_wait_ema', 0):.4f}")
    
    if result['miss_rate'] > 0:
        print(f"\n🎯 SUCCESS: Generated {result['miss_rate']:.1%} miss rate!")
        print(f"   Feedback control λ adapted from 0 to {result.get('final_lambda', 0):.4f}")
        print(f"   This shows the algorithm learning from deadline violations.")
    else:
        print(f"\n⚠️  No misses generated - scenario may still be too easy")

def compare_controllers_under_stress():
    """Compare all controllers under stress conditions"""
    print("\n" + "="*70)
    print("CONTROLLER COMPARISON UNDER STRESS")
    print("="*70)
    
    # Use the most challenging scenario
    stress_scenario = MISS_RATE_SCENARIOS["impossible-deadlines"]
    
    runner = ExperimentRunner()
    
    controllers = ['ljc', 'local-only', 'edge-only', 'offload-if-miss']
    
    print(f"Testing all controllers under impossible-deadlines scenario:")
    print(f"500M cycles, 50ms deadline - mathematically impossible for most tasks")
    print("-" * 60)
    
    for controller in controllers:
        print(f"\n🔬 Testing {controller}...")
        
        try:
            result = runner.run_single_experiment(controller, stress_scenario, 'congested', seed=42)
            
            print(f"  Miss rate: {result['miss_rate']:>6.1%}")
            print(f"  Offload rate: {result.get('offload_rate', 0):>6.1%}")
            print(f"  Avg energy: {result['avg_energy_j']:>10.6f} J")
            print(f"  Avg latency: {result['avg_latency_s']:>9.3f} s")
            
            if controller == 'ljc':
                print(f"  Final λ: {result.get('final_lambda', 0):>10.4f}")
                print(f"  Final p: {result.get('final_congestion_price', 0):>10.4f}")
                
        except Exception as e:
            print(f"  ❌ Error: {e}")

def main():
    """Run comprehensive miss rate testing"""
    
    print("🔥 COMPREHENSIVE MISS RATE TESTING")
    print("This will deliberately create challenging scenarios to test LJC's limits!")
    
    # Main miss rate testing
    miss_results = test_miss_rates()
    
    # Feedback control evolution
    test_feedback_control_evolution()
    
    # Controller comparison under extreme stress
    compare_controllers_under_stress()
    
    print("\n" + "="*70)
    print("🎯 MISS RATE TESTING COMPLETED!")
    print("="*70)
    print("\nThis testing shows:")
    print("✅ How LJC handles impossible scenarios")
    print("✅ Feedback control adaptation (λ parameter)")  
    print("✅ Graceful degradation under stress")
    print("✅ Comparison with baseline strategies under pressure")
    print("\nThese results are crucial for demonstrating algorithm robustness!")

if __name__ == '__main__':
    main()
