#!/usr/bin/env python3
"""
LJC Device Controller - implements the complete LJC algorithm
"""

import numpy as np
import time
import threading
from collections import deque
from typing import List, Optional, Callable
import logging

from core import (Task, TaskResult, SystemConfig, DecisionType, 
                  validate_task_result)
from network import NetworkSimulator
from edge_server import EdgeServer, EdgeServerSynchronous

logger = logging.getLogger('LJC_Controller')

class LJCController:
    """
    Lightweight Joint Controller - implements the complete LJC algorithm
    as described in the research paper
    """
    
    def __init__(self, config: SystemConfig, edge_server, network_simulator: NetworkSimulator):
        self.config = config
        self.edge_server = edge_server
        self.network = network_simulator
        
        # LJC algorithm state
        self.lambda_penalty = 0.0    # λ: deadline penalty parameter
        self.congestion_price = 0.0  # p: congestion price parameter
        
        # EMA tracking variables
        self.miss_rate_ema = 0.0     # m̂: miss rate estimate
        self.edge_wait_ema = 0.0     # Ŵ_edge: edge wait time estimate
        
        # Local device simulation
        self.local_queue_backlog = 0.0  # t_q_loc
        self.local_queue_lock = threading.Lock()
        
        # Results storage
        self.results: List[TaskResult] = []
        
        logger.info("LJC Controller initialized")
        logger.info(f"  Target miss rate: {config.m_target:.1%}")
        logger.info(f"  Target edge wait: {config.W_target*1000:.0f} ms")
    
    def process_task(self, task: Task) -> TaskResult:
        """
        Main LJC algorithm - process a single task
        Implements the complete decision logic from the paper
        """
        logger.debug(f"Processing task {task.task_id}")
        
        # Step 1: Get current system state
        bandwidth_estimate = self.network.get_robust_bandwidth_estimate()  # R̃_i
        edge_backlog = self.edge_server.get_backlog_estimate()  # t_q_edge
        
        with self.local_queue_lock:
            local_queue_wait = self.local_queue_backlog  # t_q_loc
        
        # Step 2: Compute local execution option
        energy_local, latency_local, frequency_selected = self._compute_local_option(task, local_queue_wait)
        
        # Step 3: Compute offload execution option
        energy_offload, latency_offload, transmission_time = self._compute_offload_option(
            task, bandwidth_estimate, edge_backlog
        )
        
        # Step 4: Compute LJC decision score
        score = self._compute_decision_score(task, energy_local, energy_offload, latency_offload)
        
        # Step 5: Make decision
        if score > 0:
            decision = DecisionType.OFFLOAD
            logger.debug(f"Decision: OFFLOAD (score={score:.3f})")
        else:
            decision = DecisionType.LOCAL
            logger.debug(f"Decision: LOCAL at {frequency_selected/1e9:.1f} GHz (score={score:.3f})")
        
        # Step 6: Execute the decision
        if decision == DecisionType.LOCAL:
            actual_latency = self._execute_local(task, frequency_selected)
            actual_energy = energy_local
            bandwidth_used = 0.0
            transmission_wait = 0.0
        else:  # OFFLOAD
            actual_latency, bandwidth_used = self._execute_offload(task, bandwidth_estimate)
            actual_energy = energy_offload
            transmission_wait = transmission_time
        
        # Step 7: Check deadline and create result
        deadline_met = actual_latency <= task.deadline_s
        
        result = TaskResult(
            task=task,
            decision=decision,
            actual_latency=actual_latency,
            deadline_met=deadline_met,
            energy_local=energy_local,
            energy_offload=energy_offload,
            energy_actual=actual_energy,
            frequency_used=frequency_selected if decision == DecisionType.LOCAL else self.config.f_edge,
            bandwidth_used=bandwidth_used,
            score=score,
            lambda_penalty=self.lambda_penalty,
            congestion_price=self.congestion_price,
            local_queue_wait=local_queue_wait,
            edge_queue_wait=edge_backlog,
            transmission_wait=transmission_wait
        )
        
        # Step 8: Update feedback controllers
        self._update_feedback_controllers(result)
        
        # Step 9: Store result and validate
        self.results.append(result)
        
        if not validate_task_result(result):
            logger.warning(f"Task result validation failed for {task.task_id}")
        
        logger.info(f"Task {task.task_id}: {decision.value}, latency={actual_latency:.3f}s, "
                   f"energy={actual_energy:.6f}J, deadline_met={deadline_met}")
        
        return result
    
    def _compute_local_option(self, task: Task, queue_wait: float) -> tuple[float, float, float]:
        """
        Compute local execution: energy, latency, frequency
        Implements two-level DVFS as per equation in paper
        """
        # Available time for computation after queue wait
        available_time = max(self.config.epsilon, task.deadline_s - queue_wait)
        
        # Required frequency to meet deadline: f_req = c_i / available_time
        f_required = task.cycles / available_time
        
        # Two-level DVFS decision
        if f_required <= self.config.f_low:
            frequency = self.config.f_low
        else:
            frequency = self.config.f_high
        
        # Compute energy: E_cmp = α * f² * c_i
        energy = self.config.alpha * frequency * frequency * task.cycles
        
        # Compute latency: T_loc = t_q_loc + c_i / f
        latency = queue_wait + (task.cycles / frequency)
        
        return energy, latency, frequency
    
    def _compute_offload_option(self, task: Task, bandwidth: float, edge_backlog: float) -> tuple[float, float, float]:
        """
        Compute offload execution: energy, latency, transmission_time
        """
        # Transmission time: t_tx = s_i / R̃_i
        transmission_time = task.input_size_bits / bandwidth
        
        # Edge computation time
        edge_compute_time = task.cycles / self.config.f_edge
        
        # Total offload latency: T_edge = t_q_tx + t_tx + t_q_edge + c_i / f_edge
        # Simplified: assume t_q_tx = 0 (immediate transmission)
        latency = transmission_time + edge_backlog + edge_compute_time
        
        # Transmission energy: E_tx = P_tx * t_tx
        energy = self.config.P_tx * transmission_time
        
        return energy, latency, transmission_time
    
    def _compute_decision_score(self, task: Task, energy_local: float, energy_offload: float, latency_offload: float) -> float:
        """
        Compute LJC decision score as per the paper:
        score = (E_cmp - E_tx) - λ * max(0, T_edge - d_i) - p * Ŵ_edge
        """
        # Energy gain from offloading
        energy_gain = energy_local - energy_offload
        
        # Deadline penalty
        deadline_penalty = self.lambda_penalty * max(0, latency_offload - task.deadline_s)
        
        # Congestion penalty
        congestion_penalty = self.congestion_price * self.edge_wait_ema
        
        score = energy_gain - deadline_penalty - congestion_penalty
        
        logger.debug(f"Score components: energy_gain={energy_gain:.6f}, "
                    f"deadline_penalty={deadline_penalty:.6f}, "
                    f"congestion_penalty={congestion_penalty:.6f}")
        
        return score
    
    def _execute_local(self, task: Task, frequency: float) -> float:
        """Execute task locally with specified frequency"""
        compute_time = task.cycles / frequency
        
        # Update local queue backlog
        with self.local_queue_lock:
            start_wait = self.local_queue_backlog
            self.local_queue_backlog += compute_time
        
        # Simulate local execution
        time.sleep(compute_time)
        
        # Update backlog when task completes
        with self.local_queue_lock:
            self.local_queue_backlog = max(0, self.local_queue_backlog - compute_time)
        
        total_latency = start_wait + compute_time
        return total_latency
    
    def _execute_offload(self, task: Task, estimated_bandwidth: float) -> tuple[float, float]:
        """Execute task on edge server"""
        start_time = time.time()
        
        # Simulate bandwidth measurement and transmission
        actual_bandwidth, upload_time = self.network.measure_bandwidth(task.input_size_bits)
        
        # Submit to edge server (this includes edge execution time)
        completion_results = []
        
        def completion_callback(result):
            completion_results.append(result)
        
        self.edge_server.submit_task(task, completion_callback)
        
        # Wait for edge completion (simplified - in real system this would be asynchronous)
        max_wait_time = task.deadline_s + 1.0  # Give extra time for completion
        wait_start = time.time()
        
        while not completion_results and (time.time() - wait_start) < max_wait_time:
            time.sleep(0.01)  # Small polling interval
        
        if not completion_results:
            # Fallback: estimate completion time
            edge_compute_time = task.cycles / self.config.f_edge
            total_latency = upload_time + edge_compute_time
        else:
            # Use actual completion time from edge server
            result = completion_results[0]
            total_latency = time.time() - start_time
        
        return total_latency, actual_bandwidth
    
    def _update_feedback_controllers(self, result: TaskResult):
        """
        Update λ and p based on observed performance
        Implements the feedback control from the paper
        """
        # Update miss rate EMA: m̂ ← (1-β)*m_i + β*m̂
        miss_indicator = 0.0 if result.deadline_met else 1.0
        self.miss_rate_ema = (1 - self.config.beta) * miss_indicator + self.config.beta * self.miss_rate_ema
        
        # Update λ (deadline penalty): λ ← max(0, λ + η_m*(m̂ - m*))
        lambda_update = self.config.eta_m * (self.miss_rate_ema - self.config.m_target)
        self.lambda_penalty = max(0, self.lambda_penalty + lambda_update)
        
        # Update edge wait EMA: Ŵ_edge ← (1-β)*W_i + β*Ŵ_edge
        current_edge_wait = result.edge_queue_wait
        self.edge_wait_ema = (1 - self.config.beta) * current_edge_wait + self.config.beta * self.edge_wait_ema
        
        # Update p (congestion price): p ← max(0, p + η_w*(Ŵ_edge - W*))
        congestion_update = self.config.eta_w * (self.edge_wait_ema - self.config.W_target)
        self.congestion_price = max(0, self.congestion_price + congestion_update)
        
        logger.debug(f"Feedback update: miss_ema={self.miss_rate_ema:.4f}, "
                    f"λ={self.lambda_penalty:.3f}, edge_wait_ema={self.edge_wait_ema:.4f}, "
                    f"p={self.congestion_price:.3f}")
    
    def get_statistics(self) -> dict:
        """Get comprehensive statistics"""
        if not self.results:
            return {"error": "No results available"}
        
        total_tasks = len(self.results)
        local_tasks = sum(1 for r in self.results if r.decision == DecisionType.LOCAL)
        offload_tasks = total_tasks - local_tasks
        missed_deadlines = sum(1 for r in self.results if not r.deadline_met)
        
        avg_energy = np.mean([r.energy_actual for r in self.results])
        avg_latency = np.mean([r.actual_latency for r in self.results])
        
        return {
            "total_tasks": total_tasks,
            "local_tasks": local_tasks,
            "offload_tasks": offload_tasks,
            "offload_rate": offload_tasks / total_tasks,
            "miss_rate": missed_deadlines / total_tasks,
            "avg_energy_j": avg_energy,
            "avg_latency_s": avg_latency,
            "edp": avg_energy * avg_latency,
            "final_lambda": self.lambda_penalty,
            "final_congestion_price": self.congestion_price,
            "final_miss_rate_ema": self.miss_rate_ema,
            "final_edge_wait_ema": self.edge_wait_ema
        }
    
    def reset(self):
        """Reset controller state"""
        self.lambda_penalty = 0.0
        self.congestion_price = 0.0
        self.miss_rate_ema = 0.0
        self.edge_wait_ema = 0.0
        
        with self.local_queue_lock:
            self.local_queue_backlog = 0.0
        
        self.results.clear()
        
        logger.info("LJC Controller reset")

def test_ljc_controller():
    """Test the LJC controller with a simple scenario"""
    print("Testing LJC Controller...")
    
    config = SystemConfig()
    
    # Create components
    network = NetworkSimulator(config, pattern="stable")
    edge_server = EdgeServerSynchronous(config)  # Use sync version for testing
    controller = LJCController(config, edge_server, network)
    
    # Test with a few tasks
    for i in range(5):
        task = Task(
            task_id=f"test_{i}",
            arrival_time=time.time(),
            cycles=np.random.uniform(5e7, 2e8),  # 50M - 200M cycles
            input_size_bits=np.random.uniform(1e6, 5e6),  # 1-5 Mbits
            deadline_s=np.random.uniform(0.1, 0.5)  # 100-500ms
        )
        
        result = controller.process_task(task)
        print(f"  Task {i}: {result.decision.value}, "
              f"latency={result.actual_latency:.3f}s, "
              f"energy={result.energy_actual:.6f}J, "
              f"deadline_met={result.deadline_met}")
    
    # Print final statistics
    stats = controller.get_statistics()
    print(f"\nFinal Statistics:")
    print(f"  Total tasks: {stats['total_tasks']}")
    print(f"  Offload rate: {stats['offload_rate']:.1%}")
    print(f"  Miss rate: {stats['miss_rate']:.1%}")
    print(f"  Average energy: {stats['avg_energy_j']:.6f} J")
    print(f"  Average latency: {stats['avg_latency_s']:.3f} s")
    print(f"  Final λ: {stats['final_lambda']:.3f}")
    print(f"  Final p: {stats['final_congestion_price']:.3f}")
    
    print("✓ LJC Controller test completed")

if __name__ == '__main__':
    test_ljc_controller()
