#!/usr/bin/env python3
"""
Ablation studies for LJC research - test importance of each component
"""

from core import SystemConfig, LATENCY_FIRST_SCENARIO, ENERGY_FIRST_SCENARIO
from experiment_runner import ExperimentRunner
from ljc_controller import LJCController
from network import NetworkSimulator
from edge_server import EdgeServerSynchronous

class LJC_NoFeedback(LJCController):
    """LJC without feedback control (fixed λ=0, p=0)"""
    
    def _update_feedback_controllers(self, result):
        # No feedback updates - keep λ=0, p=0
        pass

class LJC_NoQuantile(LJCController):
    """LJC without robust bandwidth estimation (use current BW)"""
    
    def _execute_offload(self, task, estimated_bandwidth):
        # Use current bandwidth instead of robust estimate
        actual_bandwidth = self.network.get_current_bandwidth()
        
        # Rest same as parent class but with current bandwidth
        start_time = time.time()
        measured_bw, upload_time = actual_bandwidth, task.input_size_bits / actual_bandwidth
        
        completion_results = []
        def completion_callback(result):
            completion_results.append(result)
        
        self.edge_server.submit_task(task, completion_callback)
        
        max_wait_time = task.deadline_s + 1.0
        wait_start = time.time()
        
        while not completion_results and (time.time() - wait_start) < max_wait_time:
            time.sleep(0.01)
        
        if not completion_results:
            edge_compute_time = task.cycles / self.config.f_edge
            total_latency = upload_time + edge_compute_time
        else:
            total_latency = time.time() - start_time
        
        return total_latency, actual_bandwidth

class LJC_SingleFreq(LJCController):
    """LJC with single frequency (no DVFS)"""
    
    def _compute_local_option(self, task, queue_wait):
        # Always use high frequency (no DVFS)
        frequency = self.config.f_high
        
        energy = self.config.alpha * frequency * frequency * task.cycles
        latency = queue_wait + (task.cycles / frequency)
        
        return energy, latency, frequency

def run_ablation_studies():
    """Run ablation studies to test importance of each LJC component"""
    
    print("="*60)
    print("LJC ABLATION STUDIES")
    print("="*60)
    
    config = SystemConfig()
    results = {}
    
    # Controllers to test
    controllers = {
        'ljc_full': 'Full LJC with all components',
        'ljc_no_feedback': 'LJC without feedback control',
        'ljc_no_quantile': 'LJC without robust bandwidth estimation', 
        'ljc_single_freq': 'LJC without DVFS (single frequency)'
    }
    
    for scenario_name, scenario in [("latency-first", LATENCY_FIRST_SCENARIO)]:
        print(f"\nTesting scenario: {scenario_name}")
        print("-" * 40)
        
        scenario_results = {}
        
        for controller_name, description in controllers.items():
            print(f"Running {controller_name}...")
            
            # Create components
            network = NetworkSimulator(config, pattern="variable")
            edge = EdgeServerSynchronous(config)
            
            # Create appropriate controller
            if controller_name == 'ljc_full':
                controller = LJCController(config, edge, network)
            elif controller_name == 'ljc_no_feedback':
                controller = LJC_NoFeedback(config, edge, network)
            elif controller_name == 'ljc_no_quantile':
                controller = LJC_NoQuantile(config, edge, network)
            elif controller_name == 'ljc_single_freq':
                controller = LJC_SingleFreq(config, edge, network)
            
            # Run experiment manually (simplified)
            from task_generator import TaskGenerator
            task_gen = TaskGenerator(scenario, seed=42)
            tasks = task_gen.generate_task_stream()[:20]  # Limited for ablation
            
            network.reset()
            controller.reset()
            
            completed = 0
            for task in tasks:
                try:
                    result = controller.process_task(task)
                    completed += 1
                except Exception as e:
                    print(f"  Error: {e}")
                    break
            
            # Get statistics
            stats = controller.get_statistics()
            scenario_results[controller_name] = {
                'completed': completed,
                'miss_rate': stats.get('miss_rate', 0),
                'offload_rate': stats.get('offload_rate', 0),
                'avg_energy_j': stats.get('avg_energy_j', 0),
                'avg_latency_s': stats.get('avg_latency_s', 0),
                'final_lambda': stats.get('final_lambda', 0),
                'final_p': stats.get('final_congestion_price', 0)
            }
            
            print(f"  Completed: {completed}/20 tasks")
            print(f"  Miss rate: {stats.get('miss_rate', 0):.1%}")
            print(f"  Offload rate: {stats.get('offload_rate', 0):.1%}")
            print(f"  Energy: {stats.get('avg_energy_j', 0):.6f} J")
        
        results[scenario_name] = scenario_results
    
    # Analysis
    print("\n" + "="*60)
    print("ABLATION ANALYSIS")
    print("="*60)
    
    for scenario_name, scenario_results in results.items():
        print(f"\nScenario: {scenario_name}")
        print("-" * 30)
        
        full_ljc = scenario_results['ljc_full']
        
        for variant_name, variant_results in scenario_results.items():
            if variant_name == 'ljc_full':
                continue
                
            energy_diff = variant_results['avg_energy_j'] - full_ljc['avg_energy_j']
            miss_diff = variant_results['miss_rate'] - full_ljc['miss_rate']
            
            print(f"{variant_name}:")
            print(f"  Energy impact: {energy_diff:+.6f} J ({energy_diff/full_ljc['avg_energy_j']*100:+.1f}%)")
            print(f"  Miss rate impact: {miss_diff:+.1%}")
            print(f"  Offload rate: {variant_results['offload_rate']:.1%} vs {full_ljc['offload_rate']:.1%}")
    
    return results

if __name__ == '__main__':
    import time
    run_ablation_studies()
