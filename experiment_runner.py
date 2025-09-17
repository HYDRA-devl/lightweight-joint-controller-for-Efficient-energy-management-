#!/usr/bin/env python3
"""
Experiment Runner for LJC Simulation - coordinates complete experiments
"""

import time
import threading
import numpy as np
import logging
from typing import List, Dict, Any, Type
from dataclasses import asdict
import csv
import os

from core import (SystemConfig, ScenarioConfig, Task, TaskResult, DecisionType,
                  LATENCY_FIRST_SCENARIO, ENERGY_FIRST_SCENARIO)
from network import NetworkSimulator
from edge_server import EdgeServer, EdgeServerSynchronous
from ljc_controller import LJCController
from task_generator import TaskGenerator

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('ExperimentRunner')

class BaselineController:
    """Base class for baseline controllers"""
    
    def __init__(self, name: str, config: SystemConfig, edge_server, network: NetworkSimulator):
        self.name = name
        self.config = config
        self.edge_server = edge_server
        self.network = network
        self.results: List[TaskResult] = []
        self.local_queue_backlog = 0.0
        self.local_queue_lock = threading.Lock()
    
    def process_task(self, task: Task) -> TaskResult:
        """Override in subclasses"""
        raise NotImplementedError
    
    def get_statistics(self) -> dict:
        """Get performance statistics"""
        if not self.results:
            return {"error": "No results available"}
        
        total_tasks = len(self.results)
        local_tasks = sum(1 for r in self.results if r.decision == DecisionType.LOCAL)
        offload_tasks = total_tasks - local_tasks
        missed_deadlines = sum(1 for r in self.results if not r.deadline_met)
        
        avg_energy = np.mean([r.energy_actual for r in self.results])
        avg_latency = np.mean([r.actual_latency for r in self.results])
        
        return {
            "controller": self.name,
            "total_tasks": total_tasks,
            "local_tasks": local_tasks,
            "offload_tasks": offload_tasks,
            "offload_rate": offload_tasks / total_tasks,
            "miss_rate": missed_deadlines / total_tasks,
            "avg_energy_j": avg_energy,
            "avg_latency_s": avg_latency,
            "edp": avg_energy * avg_latency
        }
    
    def reset(self):
        """Reset controller state"""
        self.results.clear()
        with self.local_queue_lock:
            self.local_queue_backlog = 0.0

class LocalOnlyController(BaselineController):
    """Baseline: Always execute locally with DVFS"""
    
    def process_task(self, task: Task) -> TaskResult:
        # Get current local queue wait
        with self.local_queue_lock:
            queue_wait = self.local_queue_backlog
        
        # DVFS decision
        available_time = max(1e-6, task.deadline_s - queue_wait)
        f_required = task.cycles / available_time
        
        if f_required <= self.config.f_low:
            frequency = self.config.f_low
        else:
            frequency = self.config.f_high
        
        # Compute energy and execution
        energy = self.config.alpha * frequency * frequency * task.cycles
        compute_time = task.cycles / frequency
        
        # Update queue
        with self.local_queue_lock:
            self.local_queue_backlog += compute_time
        
        # Simulate execution
        time.sleep(compute_time)
        
        # Update queue when done
        with self.local_queue_lock:
            self.local_queue_backlog = max(0, self.local_queue_backlog - compute_time)
        
        actual_latency = queue_wait + compute_time
        deadline_met = actual_latency <= task.deadline_s
        
        result = TaskResult(
            task=task,
            decision=DecisionType.LOCAL,
            actual_latency=actual_latency,
            deadline_met=deadline_met,
            energy_local=energy,
            energy_offload=0.0,
            energy_actual=energy,
            frequency_used=frequency,
            bandwidth_used=0.0,
            score=0.0,
            lambda_penalty=0.0,
            congestion_price=0.0,
            local_queue_wait=queue_wait,
            edge_queue_wait=0.0,
            transmission_wait=0.0
        )
        
        self.results.append(result)
        return result

class EdgeOnlyController(BaselineController):
    """Baseline: Always offload to edge"""
    
    def process_task(self, task: Task) -> TaskResult:
        # Get bandwidth estimate
        bandwidth = self.network.get_robust_bandwidth_estimate()
        
        # Measure and execute offload
        actual_bandwidth, upload_time = self.network.measure_bandwidth(task.input_size_bits)
        
        # Submit to edge
        start_time = time.time()
        completion_results = []
        
        def callback(result):
            completion_results.append(result)
        
        self.edge_server.submit_task(task, callback)
        
        # Wait for completion
        max_wait = task.deadline_s + 2.0
        wait_start = time.time()
        
        while not completion_results and (time.time() - wait_start) < max_wait:
            time.sleep(0.01)
        
        actual_latency = time.time() - start_time
        energy = self.config.P_tx * upload_time
        deadline_met = actual_latency <= task.deadline_s
        
        result = TaskResult(
            task=task,
            decision=DecisionType.OFFLOAD,
            actual_latency=actual_latency,
            deadline_met=deadline_met,
            energy_local=0.0,
            energy_offload=energy,
            energy_actual=energy,
            frequency_used=self.config.f_edge,
            bandwidth_used=actual_bandwidth,
            score=0.0,
            lambda_penalty=0.0,
            congestion_price=0.0,
            local_queue_wait=0.0,
            edge_queue_wait=0.0,
            transmission_wait=upload_time
        )
        
        self.results.append(result)
        return result

class OffloadIfMissController(BaselineController):
    """Baseline: Offload only if local execution would miss deadline"""
    
    def process_task(self, task: Task) -> TaskResult:
        # Check if local execution at high frequency can meet deadline
        with self.local_queue_lock:
            queue_wait = self.local_queue_backlog
        
        local_time_high = queue_wait + (task.cycles / self.config.f_high)
        
        if local_time_high <= task.deadline_s:
            # Execute locally
            return self._execute_local(task, queue_wait)
        else:
            # Offload to edge
            return self._execute_offload(task)
    
    def _execute_local(self, task: Task, queue_wait: float) -> TaskResult:
        # DVFS decision
        available_time = max(1e-6, task.deadline_s - queue_wait)
        f_required = task.cycles / available_time
        
        frequency = self.config.f_low if f_required <= self.config.f_low else self.config.f_high
        energy = self.config.alpha * frequency * frequency * task.cycles
        compute_time = task.cycles / frequency
        
        # Execute
        with self.local_queue_lock:
            self.local_queue_backlog += compute_time
        
        time.sleep(compute_time)
        
        with self.local_queue_lock:
            self.local_queue_backlog = max(0, self.local_queue_backlog - compute_time)
        
        actual_latency = queue_wait + compute_time
        
        result = TaskResult(
            task=task,
            decision=DecisionType.LOCAL,
            actual_latency=actual_latency,
            deadline_met=actual_latency <= task.deadline_s,
            energy_local=energy,
            energy_offload=0.0,
            energy_actual=energy,
            frequency_used=frequency,
            bandwidth_used=0.0,
            score=0.0,
            lambda_penalty=0.0,
            congestion_price=0.0,
            local_queue_wait=queue_wait,
            edge_queue_wait=0.0,
            transmission_wait=0.0
        )
        
        self.results.append(result)
        return result
    
    def _execute_offload(self, task: Task) -> TaskResult:
        # Similar to EdgeOnlyController
        actual_bandwidth, upload_time = self.network.measure_bandwidth(task.input_size_bits)
        
        start_time = time.time()
        completion_results = []
        
        def callback(result):
            completion_results.append(result)
        
        self.edge_server.submit_task(task, callback)
        
        max_wait = task.deadline_s + 2.0
        wait_start = time.time()
        
        while not completion_results and (time.time() - wait_start) < max_wait:
            time.sleep(0.01)
        
        actual_latency = time.time() - start_time
        energy = self.config.P_tx * upload_time
        
        result = TaskResult(
            task=task,
            decision=DecisionType.OFFLOAD,
            actual_latency=actual_latency,
            deadline_met=actual_latency <= task.deadline_s,
            energy_local=0.0,
            energy_offload=energy,
            energy_actual=energy,
            frequency_used=self.config.f_edge,
            bandwidth_used=actual_bandwidth,
            score=0.0,
            lambda_penalty=0.0,
            congestion_price=0.0,
            local_queue_wait=0.0,
            edge_queue_wait=0.0,
            transmission_wait=upload_time
        )
        
        self.results.append(result)
        return result

class ExperimentRunner:
    """Main experiment runner that coordinates complete experiments"""
    
    def __init__(self, config: SystemConfig = None, use_async_edge: bool = False):
        self.config = config or SystemConfig()
        self.use_async_edge = use_async_edge
        
        # Available controllers
        self.controller_classes = {
            'ljc': LJCController,
            'local-only': LocalOnlyController,
            'edge-only': EdgeOnlyController,
            'offload-if-miss': OffloadIfMissController
        }
        
        print("Experiment Runner initialized")
        print(f"  Available controllers: {list(self.controller_classes.keys())}")
        print(f"  Using {'async' if use_async_edge else 'sync'} edge server")
    
    def run_single_experiment(self, controller_name: str, scenario: ScenarioConfig,
                            network_pattern: str = "stable", seed: int = None) -> Dict[str, Any]:
        """Run a single experiment with specified controller and scenario"""
        
        if controller_name not in self.controller_classes:
            raise ValueError(f"Unknown controller: {controller_name}")
        
        logger.info(f"Starting experiment: {controller_name} on {scenario.name}")
        
        # Create components
        network = NetworkSimulator(self.config, pattern=network_pattern)
        
        if self.use_async_edge:
            edge_server = EdgeServer(self.config)
        else:
            edge_server = EdgeServerSynchronous(self.config)
        
        # Create controller
        if controller_name == 'ljc':
            controller = LJCController(self.config, edge_server, network)
        else:
            controller_class = self.controller_classes[controller_name]
            controller = controller_class(controller_name, self.config, edge_server, network)
        
        # Generate tasks
        task_gen = TaskGenerator(scenario, seed=seed)
        tasks = task_gen.generate_task_stream()
        
        # Reset everything
        network.reset()
        controller.reset()
        if hasattr(edge_server, 'reset'):
            edge_server.reset()
        
        # Run experiment
        start_time = time.time()
        completed_tasks = 0
        
        try:
            for task in tasks:
                # Wait until task arrival time (relative to start)
                relative_arrival = task.arrival_time - tasks[0].arrival_time
                current_elapsed = time.time() - start_time
                
                if current_elapsed < relative_arrival:
                    time.sleep(relative_arrival - current_elapsed)
                
                # Process task
                try:
                    result = controller.process_task(task)
                    completed_tasks += 1
                    
                    if completed_tasks % 10 == 0:
                        logger.debug(f"Completed {completed_tasks}/{len(tasks)} tasks")
                        
                except Exception as e:
                    logger.error(f"Error processing task {task.task_id}: {e}")
        
        except KeyboardInterrupt:
            logger.info("Experiment interrupted by user")
        
        finally:
            # Clean up
            if hasattr(edge_server, 'stop'):
                edge_server.stop()
        
        # Get results
        experiment_duration = time.time() - start_time
        stats = controller.get_statistics()
        network_stats = network.get_statistics()
        
        # Combine all statistics
        result = {
            **stats,
            "scenario": scenario.name,
            "network_pattern": network_pattern,
            "experiment_duration": experiment_duration,
            "completed_tasks": completed_tasks,
            "total_generated_tasks": len(tasks),
            "network_stats": network_stats
        }
        
        logger.info(f"Experiment completed: {controller_name} on {scenario.name}")
        logger.info(f"  Completed: {completed_tasks}/{len(tasks)} tasks")
        logger.info(f"  Miss rate: {result.get('miss_rate', 0):.1%}")
        logger.info(f"  Avg energy: {result.get('avg_energy_j', 0):.6f} J")
        logger.info(f"  Avg latency: {result.get('avg_latency_s', 0):.3f} s")
        
        return result
    
    def run_comparison_experiment(self, scenario: ScenarioConfig, controllers: List[str] = None,
                                network_pattern: str = "stable", seed: int = None) -> Dict[str, Dict[str, Any]]:
        """Run comparison experiment with multiple controllers"""
        
        if controllers is None:
            controllers = list(self.controller_classes.keys())
        
        logger.info(f"Running comparison experiment on {scenario.name}")
        logger.info(f"  Controllers: {controllers}")
        logger.info(f"  Network pattern: {network_pattern}")
        
        results = {}
        
        for controller_name in controllers:
            try:
                logger.info(f"Running {controller_name}...")
                result = self.run_single_experiment(
                    controller_name, scenario, network_pattern, seed
                )
                results[controller_name] = result
                
                # Small delay between experiments
                time.sleep(1.0)
                
            except Exception as e:
                logger.error(f"Failed to run {controller_name}: {e}")
                results[controller_name] = {"error": str(e)}
        
        return results
    
    def save_results(self, results: Dict[str, Any], output_dir: str, experiment_name: str):
        """Save experiment results to files"""
        os.makedirs(output_dir, exist_ok=True)
        
        # Save summary statistics
        summary_file = os.path.join(output_dir, f"{experiment_name}_summary.csv")
        
        if isinstance(results, dict) and all(isinstance(v, dict) for v in results.values()):
            # Multiple controllers
            with open(summary_file, 'w', newline='') as f:
                if results:
                    fieldnames = ['controller'] + list(next(iter(results.values())).keys())
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    
                    for controller, stats in results.items():
                        if 'error' not in stats:
                            row = {'controller': controller, **stats}
                            writer.writerow(row)
        
        logger.info(f"Results saved to {output_dir}")

def run_demo_experiment():
    """Run a quick demo experiment"""
    print("Running Demo Experiment...")
    
    # Create a shorter scenario for demo
    demo_scenario = ScenarioConfig(
        name="demo",
        duration_s=10.0,  # 10 seconds only
        arrival_rate=1.0,  # 1 task per second
        base_cycles=1e8,   # 100M cycles
        base_input_size_bits=2e6,  # 2 Mbits
        base_deadline_s=0.5,  # 500ms
    )
    
    runner = ExperimentRunner()
    
    # Test individual controllers
    controllers = ['ljc', 'local-only']
    
    for controller in controllers:
        print(f"\nTesting {controller}:")
        result = runner.run_single_experiment(controller, demo_scenario)
        print(f"  Miss rate: {result.get('miss_rate', 0):.1%}")
        print(f"  Energy: {result.get('avg_energy_j', 0):.6f} J")
        print(f"  Latency: {result.get('avg_latency_s', 0):.3f} s")

def main():
    """Main function for running experiments"""
    import argparse
    
    parser = argparse.ArgumentParser(description='LJC Experiment Runner')
    parser.add_argument('--scenario', choices=['latency-first', 'energy-first', 'demo'],
                       default='demo', help='Scenario to run')
    parser.add_argument('--controller', choices=['ljc', 'local-only', 'edge-only', 'offload-if-miss', 'all'],
                       default='all', help='Controller(s) to test')
    parser.add_argument('--network', choices=['stable', 'variable', 'congested', 'flip'],
                       default='stable', help='Network pattern')
    parser.add_argument('--output-dir', default='results', help='Output directory')
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    
    args = parser.parse_args()
    
    # Select scenario
    scenarios = {
        'latency-first': LATENCY_FIRST_SCENARIO,
        'energy-first': ENERGY_FIRST_SCENARIO,
        'demo': ScenarioConfig(
            name="demo", duration_s=30.0, arrival_rate=1.0,
            base_cycles=1e8, base_input_size_bits=2e6, base_deadline_s=0.5
        )
    }
    
    scenario = scenarios[args.scenario]
    runner = ExperimentRunner()
    
    if args.controller == 'all':
        # Run comparison
        results = runner.run_comparison_experiment(
            scenario, network_pattern=args.network, seed=args.seed
        )
        runner.save_results(results, args.output_dir, f"{args.scenario}_{args.network}")
        
        # Print summary
        print(f"\n{'='*60}")
        print(f"EXPERIMENT SUMMARY - {args.scenario.upper()}")
        print(f"{'='*60}")
        
        for controller, stats in results.items():
            if 'error' not in stats:
                print(f"{controller:>15}: Miss={stats.get('miss_rate', 0):>6.1%} "
                      f"Energy={stats.get('avg_energy_j', 0):>8.6f}J "
                      f"Latency={stats.get('avg_latency_s', 0):>6.3f}s "
                      f"EDP={stats.get('edp', 0):>8.2e}")
    else:
        # Run single controller
        result = runner.run_single_experiment(
            args.controller, scenario, args.network, args.seed
        )
        runner.save_results({args.controller: result}, args.output_dir, 
                          f"{args.scenario}_{args.controller}")

if __name__ == '__main__':
    main()
