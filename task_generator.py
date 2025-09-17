#!/usr/bin/env python3
"""
Task Generator for LJC simulation - generates realistic task streams
"""

import numpy as np
import time
import csv
from typing import List, Iterator, Optional
from dataclasses import asdict

from core import Task, ScenarioConfig, LATENCY_FIRST_SCENARIO, ENERGY_FIRST_SCENARIO

class TaskGenerator:
    """Generates task streams according to scenario specifications"""
    
    def __init__(self, scenario: ScenarioConfig, seed: Optional[int] = None):
        self.scenario = scenario
        self.rng = np.random.RandomState(seed)
        
        print(f"Task generator initialized for scenario: {scenario.name}")
        print(f"  Duration: {scenario.duration_s:.1f}s")
        print(f"  Arrival rate: {scenario.arrival_rate:.2f} tasks/s")
        print(f"  Base cycles: {scenario.base_cycles/1e6:.0f}M")
        print(f"  Base input size: {scenario.base_input_size_bits/8/1024:.1f} KB")
        print(f"  Base deadline: {scenario.base_deadline_s*1000:.0f}ms")
    
    def generate_task_stream(self, start_time: Optional[float] = None) -> List[Task]:
        """Generate complete task stream for the scenario"""
        if start_time is None:
            start_time = time.time()
        
        tasks = []
        
        # Generate arrival times using Poisson process
        arrival_times = self._generate_arrival_times(start_time)
        
        # Generate tasks for each arrival time
        for i, arrival_time in enumerate(arrival_times):
            task = self._create_task(f"{self.scenario.name}_{i:04d}", arrival_time)
            tasks.append(task)
        
        print(f"Generated {len(tasks)} tasks for {self.scenario.name} scenario")
        return tasks
    
    def generate_task_iterator(self, start_time: Optional[float] = None) -> Iterator[Task]:
        """Generate tasks on-demand (iterator interface)"""
        if start_time is None:
            start_time = time.time()
        
        arrival_times = self._generate_arrival_times(start_time)
        
        for i, arrival_time in enumerate(arrival_times):
            task = self._create_task(f"{self.scenario.name}_iter_{i:04d}", arrival_time)
            yield task
    
    def _generate_arrival_times(self, start_time: float) -> np.ndarray:
        """Generate arrival times using Poisson process"""
        # Expected number of tasks
        expected_tasks = int(self.scenario.arrival_rate * self.scenario.duration_s)
        
        # Generate more than expected to ensure we cover the full duration
        num_to_generate = int(expected_tasks * 1.5)
        
        # Generate inter-arrival times (exponentially distributed)
        inter_arrival_times = self.rng.exponential(
            1.0 / self.scenario.arrival_rate, 
            num_to_generate
        )
        
        # Compute absolute arrival times
        arrival_times = start_time + np.cumsum(inter_arrival_times)
        
        # Filter to only include tasks within the scenario duration
        valid_arrivals = arrival_times[arrival_times <= start_time + self.scenario.duration_s]
        
        return valid_arrivals
    
    def _create_task(self, task_id: str, arrival_time: float) -> Task:
        """Create a single task with realistic parameter variations"""
        # Add variation to base parameters
        cycles = self._add_variation(
            self.scenario.base_cycles,
            self.scenario.cycles_variation
        )
        
        input_size_bits = self._add_variation(
            self.scenario.base_input_size_bits,
            self.scenario.size_variation
        )
        
        deadline_s = self._add_variation(
            self.scenario.base_deadline_s,
            self.scenario.deadline_variation
        )
        
        # Ensure positive values
        cycles = max(1e6, cycles)  # At least 1M cycles
        input_size_bits = max(1e3, input_size_bits)  # At least 1 Kbit
        deadline_s = max(0.01, deadline_s)  # At least 10ms
        
        return Task(
            task_id=task_id,
            arrival_time=arrival_time,
            cycles=cycles,
            input_size_bits=input_size_bits,
            deadline_s=deadline_s
        )
    
    def _add_variation(self, base_value: float, variation_ratio: float) -> float:
        """Add random variation to a base value"""
        if variation_ratio <= 0:
            return base_value
        
        # Generate variation factor: base_value ± (variation_ratio * base_value)
        variation_range = base_value * variation_ratio
        variation = self.rng.uniform(-variation_range, variation_range)
        
        return base_value + variation
    
    def save_task_stream(self, tasks: List[Task], filename: str):
        """Save task stream to CSV file for reproducibility"""
        with open(filename, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'task_id', 'arrival_time', 'cycles', 'input_size_bits', 'deadline_s'
            ])
            writer.writeheader()
            
            for task in tasks:
                writer.writerow(asdict(task))
        
        print(f"Task stream saved to {filename}")
    
    def load_task_stream(self, filename: str) -> List[Task]:
        """Load task stream from CSV file"""
        tasks = []
        
        with open(filename, 'r') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                task = Task(
                    task_id=row['task_id'],
                    arrival_time=float(row['arrival_time']),
                    cycles=float(row['cycles']),
                    input_size_bits=float(row['input_size_bits']),
                    deadline_s=float(row['deadline_s'])
                )
                tasks.append(task)
        
        print(f"Loaded {len(tasks)} tasks from {filename}")
        return tasks
    
    def get_stream_statistics(self, tasks: List[Task]) -> dict:
        """Get statistics about the generated task stream"""
        if not tasks:
            return {}
        
        cycles_array = np.array([t.cycles for t in tasks])
        sizes_array = np.array([t.input_size_bits for t in tasks])
        deadlines_array = np.array([t.deadline_s for t in tasks])
        
        # Inter-arrival times
        arrival_times = np.array([t.arrival_time for t in tasks])
        inter_arrivals = np.diff(arrival_times)
        
        return {
            "total_tasks": len(tasks),
            "duration": arrival_times[-1] - arrival_times[0],
            "actual_arrival_rate": len(tasks) / (arrival_times[-1] - arrival_times[0]),
            
            "cycles": {
                "mean": np.mean(cycles_array),
                "std": np.std(cycles_array),
                "min": np.min(cycles_array),
                "max": np.max(cycles_array)
            },
            
            "input_size_bits": {
                "mean": np.mean(sizes_array),
                "std": np.std(sizes_array),
                "min": np.min(sizes_array),
                "max": np.max(sizes_array)
            },
            
            "deadline_s": {
                "mean": np.mean(deadlines_array),
                "std": np.std(deadlines_array),
                "min": np.min(deadlines_array),
                "max": np.max(deadlines_array)
            },
            
            "inter_arrival_time": {
                "mean": np.mean(inter_arrivals),
                "std": np.std(inter_arrivals),
                "min": np.min(inter_arrivals),
                "max": np.max(inter_arrivals)
            }
        }

class RealTimeTaskGenerator:
    """
    Real-time task generator that yields tasks at their actual arrival times
    Useful for live simulation
    """
    
    def __init__(self, scenario: ScenarioConfig, seed: Optional[int] = None):
        self.generator = TaskGenerator(scenario, seed)
        self.scenario = scenario
    
    def run_real_time_simulation(self, task_processor_callback):
        """
        Run simulation in real-time, calling the callback when each task arrives
        """
        print(f"Starting real-time simulation for {self.scenario.name}")
        start_time = time.time()
        
        tasks = self.generator.generate_task_stream(start_time)
        
        for task in tasks:
            # Wait until the task's arrival time
            current_time = time.time()
            if current_time < task.arrival_time:
                sleep_time = task.arrival_time - current_time
                time.sleep(sleep_time)
            
            # Process the task
            task_processor_callback(task)
        
        end_time = time.time()
        print(f"Real-time simulation completed in {end_time - start_time:.1f} seconds")

def test_task_generator():
    """Test the task generator functionality"""
    print("Testing Task Generator...")
    
    # Test both scenarios
    scenarios = [LATENCY_FIRST_SCENARIO, ENERGY_FIRST_SCENARIO]
    
    for scenario in scenarios:
        print(f"\nTesting {scenario.name} scenario:")
        
        # Create generator
        generator = TaskGenerator(scenario, seed=42)
        
        # Generate tasks
        tasks = generator.generate_task_stream()
        
        # Get statistics
        stats = generator.get_stream_statistics(tasks)
        
        print(f"  Generated {stats['total_tasks']} tasks")
        print(f"  Duration: {stats['duration']:.1f}s")
        print(f"  Actual arrival rate: {stats['actual_arrival_rate']:.2f} tasks/s")
        print(f"  Cycles: {stats['cycles']['mean']/1e6:.0f}M ± {stats['cycles']['std']/1e6:.0f}M")
        print(f"  Input size: {stats['input_size_bits']['mean']/8/1024:.1f} ± {stats['input_size_bits']['std']/8/1024:.1f} KB")
        print(f"  Deadline: {stats['deadline_s']['mean']*1000:.0f} ± {stats['deadline_s']['std']*1000:.0f} ms")
        
        # Test save/load
        filename = f"test_{scenario.name}_tasks.csv"
        generator.save_task_stream(tasks, filename)
        loaded_tasks = generator.load_task_stream(filename)
        
        assert len(loaded_tasks) == len(tasks)
        print(f"  ✓ Save/load test passed")
        
        # Clean up
        import os
        os.remove(filename)
    
    print("\n✓ Task generator tests completed")

if __name__ == '__main__':
    test_task_generator()
