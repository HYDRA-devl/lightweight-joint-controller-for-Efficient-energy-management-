#!/usr/bin/env python3
"""
Integration test and simple runner for LJC Simulation
"""

import sys
import os
import time
import traceback

# Add current directory to path
sys.path.insert(0, os.getcwd())

def test_all_components():
    """Test all components individually"""
    print("="*60)
    print("LJC SIMULATION - COMPONENT TESTING")
    print("="*60)
    
    # Test 1: Core data structures
    print("\n1. Testing Core Data Structures...")
    try:
        from core import SystemConfig, Task, LATENCY_FIRST_SCENARIO
        
        config = SystemConfig()
        config.validate()
        
        task = Task(
            task_id="test",
            arrival_time=time.time(),
            cycles=1e8,
            input_size_bits=1e6,
            deadline_s=0.5
        )
        
        print("   ✓ Core data structures working")
    except Exception as e:
        print(f"   ✗ Core data structures failed: {e}")
        return False
    
    # Test 2: Network Simulator
    print("\n2. Testing Network Simulator...")
    try:
        from network import NetworkSimulator
        
        network = NetworkSimulator(config, "stable")
        bw = network.get_current_bandwidth()
        robust_bw = network.get_robust_bandwidth_estimate()
        
        measured_bw, upload_time = network.measure_bandwidth(1e6)
        
        print(f"   ✓ Network simulator working (BW: {robust_bw/1e6:.1f} Mbps)")
    except Exception as e:
        print(f"   ✗ Network simulator failed: {e}")
        return False
    
    # Test 3: Edge Server
    print("\n3. Testing Edge Server...")
    try:
        from edge_server import EdgeServerSynchronous
        
        edge = EdgeServerSynchronous(config)
        result = edge.submit_task_sync(task)
        
        print(f"   ✓ Edge server working (compute: {result['compute_time']:.3f}s)")
    except Exception as e:
        print(f"   ✗ Edge server failed: {e}")
        return False
    
    # Test 4: Task Generator
    print("\n4. Testing Task Generator...")
    try:
        from task_generator import TaskGenerator
        from core import ScenarioConfig
        
        demo_scenario = ScenarioConfig(
            name="test", duration_s=5.0, arrival_rate=2.0,
            base_cycles=1e8, base_input_size_bits=1e6, base_deadline_s=0.3
        )
        
        gen = TaskGenerator(demo_scenario, seed=42)
        tasks = gen.generate_task_stream()
        
        print(f"   ✓ Task generator working ({len(tasks)} tasks)")
    except Exception as e:
        print(f"   ✗ Task generator failed: {e}")
        return False
    
    # Test 5: LJC Controller
    print("\n5. Testing LJC Controller...")
    try:
        from ljc_controller import LJCController
        
        controller = LJCController(config, edge, network)
        result = controller.process_task(task)
        
        print(f"   ✓ LJC controller working (decision: {result.decision.value})")
    except Exception as e:
        print(f"   ✗ LJC controller failed: {e}")
        traceback.print_exc()
        return False
    
    print("\n✓ ALL COMPONENTS WORKING!")
    return True

def run_quick_experiment():
    """Run a quick end-to-end experiment"""
    print("\n" + "="*60)
    print("QUICK END-TO-END EXPERIMENT")
    print("="*60)
    
    try:
        from experiment_runner import ExperimentRunner
        from core import ScenarioConfig
        
        # Create a very short scenario for quick testing
        quick_scenario = ScenarioConfig(
            name="quick_test",
            duration_s=5.0,     # 5 seconds
            arrival_rate=1.0,   # 1 task/second
            base_cycles=5e7,    # 50M cycles
            base_input_size_bits=1e6,  # 1 Mbit
            base_deadline_s=0.3,  # 300ms
        )
        
        runner = ExperimentRunner(use_async_edge=False)  # Use sync for simplicity
        
        # Test LJC controller
        print("\nTesting LJC Controller:")
        result_ljc = runner.run_single_experiment('ljc', quick_scenario, 'stable', seed=42)
        
        print(f"  Tasks: {result_ljc['completed_tasks']}/{result_ljc['total_generated_tasks']}")
        print(f"  Miss rate: {result_ljc['miss_rate']:.1%}")
        print(f"  Offload rate: {result_ljc['offload_rate']:.1%}")
        print(f"  Avg energy: {result_ljc['avg_energy_j']:.6f} J")
        print(f"  Avg latency: {result_ljc['avg_latency_s']:.3f} s")
        
        # Test baseline controller
        print("\nTesting Local-Only Controller:")
        result_local = runner.run_single_experiment('local-only', quick_scenario, 'stable', seed=42)
        
        print(f"  Tasks: {result_local['completed_tasks']}/{result_local['total_generated_tasks']}")
        print(f"  Miss rate: {result_local['miss_rate']:.1%}")
        print(f"  Avg energy: {result_local['avg_energy_j']:.6f} J")
        print(f"  Avg latency: {result_local['avg_latency_s']:.3f} s")
        
        # Comparison
        print("\n" + "-"*40)
        print("COMPARISON:")
        print(f"LJC Energy:      {result_ljc['avg_energy_j']:.6f} J")
        print(f"Local Energy:    {result_local['avg_energy_j']:.6f} J")
        print(f"Energy Savings:  {((result_local['avg_energy_j'] - result_ljc['avg_energy_j']) / result_local['avg_energy_j'] * 100):+.1f}%")
        print(f"LJC Miss Rate:   {result_ljc['miss_rate']:.1%}")
        print(f"Local Miss Rate: {result_local['miss_rate']:.1%}")
        
        print("\n✓ END-TO-END EXPERIMENT SUCCESSFUL!")
        return True
        
    except Exception as e:
        print(f"\n✗ Experiment failed: {e}")
        traceback.print_exc()
        return False

def run_full_comparison():
    """Run a comparison of all controllers"""
    print("\n" + "="*60)
    print("FULL CONTROLLER COMPARISON")
    print("="*60)
    
    try:
        from experiment_runner import ExperimentRunner
        from core import ScenarioConfig
        
        # Slightly longer scenario for better results
        test_scenario = ScenarioConfig(
            name="comparison_test",
            duration_s=20.0,    # 20 seconds
            arrival_rate=1.5,   # 1.5 tasks/second
            base_cycles=1e8,    # 100M cycles
            base_input_size_bits=2e6,  # 2 Mbits
            base_deadline_s=0.4,  # 400ms
        )
        
        runner = ExperimentRunner(use_async_edge=False)
        
        # Run all controllers
        controllers = ['ljc', 'local-only', 'edge-only', 'offload-if-miss']
        results = {}
        
        for controller in controllers:
            print(f"\nRunning {controller}...")
            try:
                result = runner.run_single_experiment(controller, test_scenario, 'stable', seed=42)
                results[controller] = result
                
                print(f"  ✓ {controller}: Miss={result['miss_rate']:.1%}, "
                      f"Energy={result['avg_energy_j']:.6f}J, "
                      f"Latency={result['avg_latency_s']:.3f}s")
            except Exception as e:
                print(f"  ✗ {controller} failed: {e}")
                results[controller] = {"error": str(e)}
        
        # Print comparison table
        print("\n" + "="*80)
        print("FINAL COMPARISON RESULTS")
        print("="*80)
        print(f"{'Controller':<15} {'Miss Rate':<10} {'Energy (J)':<12} {'Latency (s)':<12} {'EDP':<12}")
        print("-"*80)
        
        for controller, result in results.items():
            if 'error' not in result:
                print(f"{controller:<15} {result['miss_rate']:>9.1%} "
                      f"{result['avg_energy_j']:>11.6f} "
                      f"{result['avg_latency_s']:>11.3f} "
                      f"{result['edp']:>11.2e}")
        
        print("\n✓ FULL COMPARISON COMPLETED!")
        return True
        
    except Exception as e:
        print(f"\n✗ Full comparison failed: {e}")
        traceback.print_exc()
        return False

def main():
    """Main test runner"""
    print("LJC Simulation Test Runner")
    print("Testing all components and running experiments...")
    
    # Step 1: Test individual components
    if not test_all_components():
        print("\n❌ Component tests failed. Stopping.")
        sys.exit(1)
    
    # Step 2: Run quick experiment
    if not run_quick_experiment():
        print("\n❌ Quick experiment failed. Stopping.")
        sys.exit(1)
    
    # Step 3: Run full comparison
    if not run_full_comparison():
        print("\n❌ Full comparison failed.")
        sys.exit(1)
    
    # Success!
    print("\n" + "="*60)
    print("🎉 ALL TESTS PASSED! LJC SIMULATION IS WORKING!")
    print("="*60)
    
    print("\nYou can now run experiments using:")
    print("  python experiment_runner.py --scenario demo --controller all")
    print("  python experiment_runner.py --scenario latency-first --controller ljc")
    print("  python experiment_runner.py --scenario energy-first --controller all")
    
    print("\nAvailable scenarios: demo, latency-first, energy-first")
    print("Available controllers: ljc, local-only, edge-only, offload-if-miss, all")
    print("Available network patterns: stable, variable, congested, flip")

if __name__ == '__main__':
    main()
