#!/usr/bin/env python3
"""
Quick test of the fixed LJC simulation
"""

import sys
import os
import time

# Change to the simulation directory
sys.path.insert(0, 'C:/Users/PC-HP/Desktop/ahmed/mcptest/LJC_Simulation')
os.chdir('C:/Users/PC-HP/Desktop/ahmed/mcptest/LJC_Simulation')

print("Testing Fixed LJC Simulation Components...")

try:
    # Test core components
    from core import SystemConfig, Task
    from network import NetworkSimulator
    from edge_server import EdgeServerSynchronous
    from ljc_controller import LJCController
    
    print("✓ All imports successful")
    
    # Create system config
    config = SystemConfig()
    config.validate()
    print("✓ System configuration valid")
    
    # Test network simulator
    network = NetworkSimulator(config, "stable")
    bandwidth = network.get_robust_bandwidth_estimate()
    print(f"✓ Network simulator working (BW: {bandwidth/1e6:.1f} Mbps)")
    
    # Test edge server
    edge = EdgeServerSynchronous(config)
    print("✓ Edge server initialized")
    
    # Test task creation
    task = Task(
        task_id="test",
        arrival_time=time.time(),
        cycles=1e8,
        input_size_bits=1e6,
        deadline_s=0.5
    )
    print("✓ Task created")
    
    # Test LJC Controller
    controller = LJCController(config, edge, network)
    print("✓ LJC Controller initialized")
    
    # Test task processing
    result = controller.process_task(task)
    print(f"✓ Task processed: {result.decision.value}, "
          f"latency={result.actual_latency:.3f}s, "
          f"deadline_met={result.deadline_met}")
    
    print("\n🎉 ALL COMPONENTS WORKING!")
    print("✓ LJC simulation is ready to use")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
