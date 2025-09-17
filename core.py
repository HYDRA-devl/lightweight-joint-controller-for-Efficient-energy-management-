#!/usr/bin/env python3
"""
Core data structures for LJC simulation
"""

import time
from dataclasses import dataclass
from typing import Optional, List
from enum import Enum

class DecisionType(Enum):
    LOCAL = "local"
    OFFLOAD = "offload"

@dataclass
class Task:
    """Represents a computational task"""
    task_id: str
    arrival_time: float
    cycles: float           # c_i: computation cycles
    input_size_bits: float  # s_i: input data size in bits
    deadline_s: float       # d_i: relative deadline in seconds
    
    def __post_init__(self):
        """Validate task parameters"""
        if self.cycles <= 0:
            raise ValueError("Cycles must be positive")
        if self.input_size_bits < 0:
            raise ValueError("Input size cannot be negative")
        if self.deadline_s <= 0:
            raise ValueError("Deadline must be positive")

@dataclass
class TaskResult:
    """Results of task execution"""
    task: Task
    decision: DecisionType
    
    # Execution details
    actual_latency: float
    deadline_met: bool
    
    # Energy consumption
    energy_local: float      # Energy if executed locally
    energy_offload: float    # Energy for offloading (transmission)
    energy_actual: float     # Actual energy consumed
    
    # System state
    frequency_used: float    # CPU frequency used (local) or edge frequency
    bandwidth_used: float    # Network bandwidth used (if offloaded)
    
    # LJC algorithm details
    score: float            # Decision score
    lambda_penalty: float   # Deadline penalty parameter
    congestion_price: float # Congestion price parameter
    
    # Queue states
    local_queue_wait: float
    edge_queue_wait: float
    transmission_wait: float
    
    def get_latency_breakdown(self) -> dict:
        """Get breakdown of latency components"""
        return {
            "queue_wait": self.local_queue_wait if self.decision == DecisionType.LOCAL else self.edge_queue_wait,
            "transmission": self.transmission_wait if self.decision == DecisionType.OFFLOAD else 0.0,
            "computation": self.actual_latency - self.local_queue_wait - self.transmission_wait,
            "total": self.actual_latency
        }

@dataclass
class SystemConfig:
    """System configuration parameters"""
    # Device CPU frequencies (Hz)
    f_low: float = 1.2e9
    f_high: float = 2.0e9
    
    # Edge CPU frequency (Hz)
    f_edge: float = 3.0e9
    
    # Energy parameters
    alpha: float = 1e-27     # Energy coefficient for computation
    P_tx: float = 1.0        # Transmission power (W)
    
    # Bandwidth estimation parameters
    bandwidth_window_size: int = 20
    bandwidth_quantile: float = 0.2
    
    # Feedback control parameters
    beta: float = 0.95       # EMA smoothing factor
    eta_m: float = 0.1       # Miss rate step size
    eta_w: float = 0.1       # Wait time step size
    m_target: float = 0.01   # Target miss rate (1%)
    W_target: float = 0.05   # Target edge wait time (50ms)
    
    # Simulation parameters
    epsilon: float = 1e-6    # Small value to avoid division by zero
    
    def validate(self):
        """Validate configuration parameters"""
        assert self.f_low > 0 and self.f_high > self.f_low
        assert self.f_edge > 0
        assert self.alpha > 0 and self.P_tx > 0
        assert 0 < self.beta < 1
        assert self.eta_m > 0 and self.eta_w > 0
        assert 0 < self.m_target < 1
        assert self.W_target > 0

@dataclass
class ScenarioConfig:
    """Experiment scenario configuration"""
    name: str
    duration_s: float        # Total experiment duration
    arrival_rate: float      # Tasks per second (lambda for Poisson)
    
    # Task parameters (base values, actual tasks will have variations)
    base_cycles: float
    base_input_size_bits: float
    base_deadline_s: float
    
    # Variation parameters (±percentage)
    cycles_variation: float = 0.1
    size_variation: float = 0.1
    deadline_variation: float = 0.05
    
    def get_estimated_task_count(self) -> int:
        """Estimate number of tasks in this scenario"""
        return int(self.arrival_rate * self.duration_s * 1.2)  # 20% buffer

# Predefined scenarios based on the document
LATENCY_FIRST_SCENARIO = ScenarioConfig(
    name="latency-first",
    duration_s=60.0,
    arrival_rate=2.0,
    base_cycles=2.0e8,        # 200M cycles
    base_input_size_bits=4e6, # 4 Mbits = 0.5 MB
    base_deadline_s=0.20,     # 200ms - tight deadline
    cycles_variation=0.1,
    deadline_variation=0.05
)

ENERGY_FIRST_SCENARIO = ScenarioConfig(
    name="energy-first", 
    duration_s=120.0,
    arrival_rate=0.5,
    base_cycles=1.0e9,        # 1B cycles
    base_input_size_bits=8e6, # 8 Mbits = 1 MB
    base_deadline_s=2.0,      # 2 seconds - loose deadline
    cycles_variation=0.1,
    deadline_variation=0.1
)

def validate_task_result(result: TaskResult) -> bool:
    """Validate a task result for consistency"""
    try:
        # Basic validations
        assert result.actual_latency > 0
        assert result.energy_actual >= 0
        assert result.frequency_used > 0
        
        # Decision consistency
        if result.decision == DecisionType.LOCAL:
            assert result.transmission_wait == 0
            assert result.frequency_used in [result.task.cycles / result.actual_latency]  # Approximate check
        else:  # OFFLOAD
            assert result.transmission_wait > 0
            assert result.bandwidth_used > 0
        
        # Energy consistency
        assert result.energy_actual == (result.energy_local if result.decision == DecisionType.LOCAL else result.energy_offload)
        
        return True
    except AssertionError:
        return False

if __name__ == '__main__':
    # Test the data structures
    config = SystemConfig()
    config.validate()
    print("✓ SystemConfig validation passed")
    
    # Test task creation
    task = Task(
        task_id="test_001",
        arrival_time=time.time(),
        cycles=1e8,
        input_size_bits=1e6,
        deadline_s=0.5
    )
    print(f"✓ Task created: {task.task_id}")
    
    # Test scenarios
    for scenario in [LATENCY_FIRST_SCENARIO, ENERGY_FIRST_SCENARIO]:
        count = scenario.get_estimated_task_count()
        print(f"✓ Scenario {scenario.name}: ~{count} tasks")
    
    print("✓ All core data structures working correctly")
