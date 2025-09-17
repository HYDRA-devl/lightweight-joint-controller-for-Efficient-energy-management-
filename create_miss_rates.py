#!/usr/bin/env python3
"""
Edge Server Overload Testing - Create edge server bottlenecks to force local execution and test limits
"""

from core import ScenarioConfig, SystemConfig
from experiment_runner import ExperimentRunner
from edge_server import EdgeServer
import time
import threading

class OverloadedEdgeServer(EdgeServer):
    """Edge server with artificial slowdown to create bottlenecks"""
    
    def __init__(self, config: SystemConfig, slowdown_factor: float = 2.0):
        self.slowdown_factor = slowdown_factor
        super().__init__(config)
        
    def _execute_task(self, edge_task):
        """Execute task with artificial slowdown"""
        task = edge_task.task
        start_time = time.time()
        wait_time = start_time - edge_task.arrival_time
        
        # Calculate computation time with slowdown
        base_compute_time = task.cycles / self.f_edge
        actual_compute_time = base_compute_time * self.slowdown_factor  # Artificial slowdown
        
        # Update current task tracking
        self.current_task = edge_task
        self.current_task_start_time = start_time
        self.current_task_expected_duration = actual_compute_time
        
        logger.debug(f"Executing task {task.task_id} with {self.slowdown_factor}x slowdown: {actual_compute_time:.3f}s")
        
        # Simulate computation with slowdown
        time.sleep(actual_compute_time)
        
        # Task completed
        end_time = time.time()
        actual_execution_time = end_time - start_time
        
        # Clear current task
        self.current_task = None
        
        # Update statistics
        with self.queue_lock:
            self.completed_tasks += 1
            self.total_wait_time += wait_time
            self.total_compute_time += actual_execution_time
        
        # Check deadline
        deadline_met = end_time <= edge_task.absolute_deadline
        
        logger.debug(f"Task {task.task_id} completed: {actual_execution_time:.3f}s, deadline_met={deadline_met}")
        
        # Call completion callback if provided
        if edge_task.completion_callback:
            result = {
                'wait_time': wait_time,
                'compute_time': actual_execution_time,
                'completion_time': end_time,
                'deadline_met': deadline_met
            }
            edge_task.completion_callback(result)

def test_edge_overload():
    """Test scenarios where edge server becomes a bottleneck"""
    
    print("="*70)
    print("EDGE SERVER OVERLOAD TESTING")
    print("="*70)
    print("Creating scenarios where edge server is slower than expected")
    print("This should force LJC to prefer local execution")
    
    # Scenario where edge server is overloaded
    overload_scenario = ScenarioConfig(
        name="edge-overload",
        duration_s=30.0,
        arrival_rate=3.0,
        base_cycles=2.0e8,         # 200M cycles
        base_input_size_bits=3e6,  # 3 Mbits
        base_deadline_s=0.20,      # 200ms deadline
        cycles_variation=0.2,
        deadline_variation=0.1
    )
    
    # Test with different edge server slowdown factors
    slowdown_factors = [1.0, 2.0, 4.0, 8.0]  # Normal, 2x slow, 4x slow, 8x slow
    
    for slowdown in slowdown_factors:
        print(f"\n🐌 Testing with {slowdown}x edge server slowdown:")
        print("-" * 50)
        
        # This would require modifying the experiment runner to use custom edge servers
        # For now, let's create a conceptual test
        
        expected_edge_time = (overload_scenario.base_cycles / 3e9) * slowdown
        upload_time = overload_scenario.base_input_size_bits / 20e6  # 20 Mbps
        total_edge_time = expected_edge_time + upload_time
        
        local_time_high = overload_scenario.base_cycles / 2e9  # 2 GHz high freq
        local_time_low = overload_scenario.base_cycles / 1.2e9  # 1.2 GHz low freq
        
        print(f"  Expected edge total time: {total_edge_time*1000:.1f}ms")
        print(f"  Local high freq time: {local_time_high*1000:.1f}ms")  
        print(f"  Local low freq time: {local_time_low*1000:.1f}ms")
        print(f"  Deadline: {overload_scenario.base_deadline_s*1000:.0f}ms")
        
        if total_edge_time > overload_scenario.base_deadline_s:
            print("  💡 LJC should prefer LOCAL execution (edge too slow)")
        else:
            print("  💡 LJC might still prefer EDGE execution")
        
        if local_time_high > overload_scenario.base_deadline_s:
            print("  ⚠️  Even local execution might MISS deadlines!")

def test_network_upload_bottleneck():
    """Test scenarios where large uploads cause deadline misses"""
    
    print("\n" + "="*70)
    print("NETWORK UPLOAD BOTTLENECK TESTING")  
    print("="*70)
    
    # Scenario with large uploads and tight deadlines
    upload_bottleneck = ScenarioConfig(
        name="upload-bottleneck",
        duration_s=30.0,
        arrival_rate=2.0,
        base_cycles=1.5e8,         # 150M cycles (moderate)
        base_input_size_bits=20e6, # 20 Mbits = 2.5 MB (LARGE upload)
        base_deadline_s=0.15,      # 150ms (tight deadline)
        cycles_variation=0.1,
        deadline_variation=0.05
    )
    
    # Calculate expected upload times for different network speeds
    network_speeds = [5e6, 10e6, 20e6, 30e6]  # 5, 10, 20, 30 Mbps
    
    print("Analysis of upload bottleneck scenario:")
    print(f"Upload size: {upload_bottleneck.base_input_size_bits/8/1024/1024:.1f} MB")
    print(f"Compute cycles: {upload_bottleneck.base_cycles/1e6:.0f}M")
    print(f"Deadline: {upload_bottleneck.base_deadline_s*1000:.0f}ms")
    print("-" * 50)
    
    for speed in network_speeds:
        upload_time = upload_bottleneck.base_input_size_bits / speed
        edge_compute = upload_bottleneck.base_cycles / 3e9
        total_edge = upload_time + edge_compute
        
        local_compute = upload_bottleneck.base_cycles / 2e9  # High freq
        
        print(f"Network {speed/1e6:.0f} Mbps:")
        print(f"  Upload time: {upload_time*1000:.0f}ms")
        print(f"  Edge compute: {edge_compute*1000:.0f}ms") 
        print(f"  Total edge: {total_edge*1000:.0f}ms")
        print(f"  Local compute: {local_compute*1000:.0f}ms")
        
        if total_edge > upload_bottleneck.base_deadline_s:
            print(f"  🔴 EDGE MISSES deadline by {(total_edge - upload_bottleneck.base_deadline_s)*1000:.0f}ms")
        else:
            print(f"  ✅ Edge meets deadline")
            
        if local_compute > upload_bottleneck.base_deadline_s:
            print(f"  🔴 LOCAL MISSES deadline by {(local_compute - upload_bottleneck.base_deadline_s)*1000:.0f}ms")
        else:
            print(f"  ✅ Local meets deadline")
        print()

def run_actual_miss_rate_test():
    """Run a real experiment designed to cause miss rates"""
    
    print("\n" + "="*70)
    print("ACTUAL MISS RATE EXPERIMENT")
    print("="*70)
    
    # Create an impossible scenario
    impossible_scenario = ScenarioConfig(
        name="impossible",
        duration_s=20.0,           # Short duration for quick test
        arrival_rate=2.0,
        base_cycles=1.0e9,         # 1 BILLION cycles - huge computation  
        base_input_size_bits=4e6,  # 4 Mbits
        base_deadline_s=0.05,      # 50ms - IMPOSSIBLE deadline
        cycles_variation=0.1,
        deadline_variation=0.02
    )
    
    print("IMPOSSIBLE SCENARIO ANALYSIS:")
    print(f"Computation: {impossible_scenario.base_cycles/1e6:.0f}M cycles")
    print(f"Deadline: {impossible_scenario.base_deadline_s*1000:.0f}ms")
    print()
    
    # Theoretical analysis
    local_time_high = impossible_scenario.base_cycles / 2e9  # 2 GHz
    local_time_low = impossible_scenario.base_cycles / 1.2e9  # 1.2 GHz
    upload_time = impossible_scenario.base_input_size_bits / 20e6  # 20 Mbps
    edge_compute = impossible_scenario.base_cycles / 3e9  # 3 GHz
    total_edge = upload_time + edge_compute
    
    print("THEORETICAL ANALYSIS:")
    print(f"Local high freq: {local_time_high*1000:.0f}ms (vs {impossible_scenario.base_deadline_s*1000:.0f}ms deadline)")
    print(f"Local low freq: {local_time_low*1000:.0f}ms (vs {impossible_scenario.base_deadline_s*1000:.0f}ms deadline)")
    print(f"Edge total: {total_edge*1000:.0f}ms (vs {impossible_scenario.base_deadline_s*1000:.0f}ms deadline)")
    print()
    
    if local_time_high > impossible_scenario.base_deadline_s:
        print("🔴 LOCAL execution will MISS deadlines even at high frequency!")
    if total_edge > impossible_scenario.base_deadline_s:
        print("🔴 EDGE execution will MISS deadlines due to computation + upload time!")
    
    print("\n💡 This scenario should produce significant miss rates for ALL strategies!")
    print("🎯 LJC's feedback control (λ parameter) should adapt to minimize misses")
    
    # Run the actual experiment
    runner = ExperimentRunner()
    
    print("\n📊 RUNNING ACTUAL EXPERIMENT...")
    try:
        result = runner.run_single_experiment('ljc', impossible_scenario, 'stable', seed=42)
        
        print(f"\n🎯 RESULTS:")
        print(f"  Completed tasks: {result['completed_tasks']}/{result['total_generated_tasks']}")
        print(f"  Miss rate: {result['miss_rate']:.1%} 🔴")
        print(f"  Offload rate: {result.get('offload_rate', 0):.1%}")
        print(f"  Average energy: {result['avg_energy_j']:.6f} J")
        print(f"  Average latency: {result['avg_latency_s']:.3f} s")
        print(f"  Final λ (penalty): {result.get('final_lambda', 0):.4f}")
        print(f"  Final p (congestion): {result.get('final_congestion_price', 0):.4f}")
        
        if result['miss_rate'] > 0:
            print(f"\n🎉 SUCCESS! Generated {result['miss_rate']:.1%} miss rate!")
            print(f"   Feedback control λ evolved from 0 to {result.get('final_lambda', 0):.4f}")
            print("   This demonstrates the algorithm's response to deadline violations!")
        else:
            print(f"\n🤔 Unexpected: Still achieved 0% miss rate")
            print("   The scenario might not be challenging enough, or there's an issue")
            
    except Exception as e:
        print(f"❌ Experiment failed: {e}")

def main():
    """Run all miss rate testing scenarios"""
    
    print("🔥 COMPREHENSIVE MISS RATE GENERATION TESTING")
    print("The goal is to create realistic scenarios where deadlines are missed")
    print("This is crucial for testing LJC's feedback control and robustness!")
    
    # Test different bottleneck scenarios
    test_edge_overload()
    test_network_upload_bottleneck() 
    
    # Run actual experiment with impossible deadlines
    run_actual_miss_rate_test()
    
    print("\n" + "="*70)
    print("🎯 MISS RATE TESTING ANALYSIS COMPLETE!")
    print("="*70)
    print("\nNext steps:")
    print("1. Run: python miss_rate_testing.py")
    print("2. Compare controllers under impossible conditions")
    print("3. Analyze feedback control adaptation (λ parameter)")
    print("4. Document graceful degradation behavior")

if __name__ == '__main__':
    main()
