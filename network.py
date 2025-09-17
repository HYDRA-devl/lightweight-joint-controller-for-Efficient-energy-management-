#!/usr/bin/env python3
"""
Network simulator for LJC - handles bandwidth estimation and patterns
"""

import numpy as np
import time
from collections import deque
from typing import List, Optional
from core import SystemConfig

class NetworkSimulator:
    """Simulates network conditions with realistic bandwidth patterns"""
    
    def __init__(self, config: SystemConfig, pattern: str = "stable"):
        self.config = config
        self.pattern = pattern
        
        # Bandwidth history for quantile estimation
        self.bandwidth_history = deque(maxlen=config.bandwidth_window_size)
        
        # Pattern state
        self.current_bandwidth = 20e6  # Start at 20 Mbps
        self.pattern_state = 0
        self.last_pattern_update = time.time()
        
        # Initialize history with stable values
        for _ in range(config.bandwidth_window_size // 2):
            self.bandwidth_history.append(self.current_bandwidth)
            
        print(f"Network simulator initialized with {pattern} pattern")
    
    def get_current_bandwidth(self) -> float:
        """Get current instantaneous bandwidth"""
        self._update_bandwidth_pattern()
        return self.current_bandwidth
    
    def get_robust_bandwidth_estimate(self) -> float:
        """Get robust bandwidth estimate using quantile (R_tilde)"""
        if len(self.bandwidth_history) == 0:
            return 10e6  # Default 10 Mbps
        
        # Use quantile as specified in the LJC algorithm
        bandwidth_array = np.array(self.bandwidth_history)
        return np.quantile(bandwidth_array, self.config.bandwidth_quantile)
    
    def measure_bandwidth(self, data_size_bits: float) -> tuple[float, float]:
        """
        Simulate bandwidth measurement by uploading data
        Returns: (measured_bandwidth, upload_time)
        """
        current_bw = self.get_current_bandwidth()
        
        # Add some measurement noise (±10%)
        noise_factor = np.random.uniform(0.9, 1.1)
        measured_bw = current_bw * noise_factor
        
        # Calculate upload time
        upload_time = data_size_bits / measured_bw
        
        # Add to history for future estimates
        self.bandwidth_history.append(measured_bw)
        
        return measured_bw, upload_time
    
    def _update_bandwidth_pattern(self):
        """Update bandwidth according to the selected pattern"""
        current_time = time.time()
        
        if self.pattern == "stable":
            # Stable around 20 Mbps with small variations
            self.current_bandwidth = 20e6 + np.random.normal(0, 1e6)
            
        elif self.pattern == "variable":
            # Variable between 10-30 Mbps
            base = 20e6
            variation = 10e6 * np.sin(current_time / 10.0)  # 10-second period
            self.current_bandwidth = base + variation + np.random.normal(0, 2e6)
            
        elif self.pattern == "congested":
            # Periodic congestion: good (30 Mbps) -> bad (5 Mbps) -> good
            period = 30.0  # 30 seconds
            phase = (current_time % period) / period
            
            if phase < 0.6:  # Good period (60% of time)
                self.current_bandwidth = 30e6 + np.random.normal(0, 3e6)
            else:  # Congested period (40% of time)
                self.current_bandwidth = 5e6 + np.random.normal(0, 1e6)
                
        elif self.pattern == "flip":
            # Flip between 5 and 30 Mbps every 15 seconds
            if current_time - self.last_pattern_update > 15.0:
                self.pattern_state = 1 - self.pattern_state
                self.last_pattern_update = current_time
            
            if self.pattern_state == 0:
                self.current_bandwidth = 5e6 + np.random.normal(0, 0.5e6)
            else:
                self.current_bandwidth = 30e6 + np.random.normal(0, 2e6)
        
        # Ensure bandwidth is always positive
        self.current_bandwidth = max(1e6, self.current_bandwidth)  # At least 1 Mbps
    
    def get_statistics(self) -> dict:
        """Get network statistics"""
        if len(self.bandwidth_history) == 0:
            return {"error": "No bandwidth measurements"}
        
        history = np.array(self.bandwidth_history)
        return {
            "current_bandwidth_mbps": self.current_bandwidth / 1e6,
            "robust_estimate_mbps": self.get_robust_bandwidth_estimate() / 1e6,
            "avg_bandwidth_mbps": np.mean(history) / 1e6,
            "min_bandwidth_mbps": np.min(history) / 1e6,
            "max_bandwidth_mbps": np.max(history) / 1e6,
            "std_bandwidth_mbps": np.std(history) / 1e6,
            "pattern": self.pattern,
            "samples": len(self.bandwidth_history)
        }
    
    def reset(self):
        """Reset the network simulator state"""
        self.bandwidth_history.clear()
        self.current_bandwidth = 20e6
        self.pattern_state = 0
        self.last_pattern_update = time.time()
        
        # Reinitialize with some stable values
        for _ in range(self.config.bandwidth_window_size // 2):
            self.bandwidth_history.append(self.current_bandwidth)

class BandwidthLogger:
    """Helper class to log bandwidth measurements for analysis"""
    
    def __init__(self):
        self.measurements = []
    
    def log(self, timestamp: float, current_bw: float, robust_estimate: float):
        """Log a bandwidth measurement"""
        self.measurements.append({
            "timestamp": timestamp,
            "current_bandwidth": current_bw,
            "robust_estimate": robust_estimate
        })
    
    def save_to_csv(self, filename: str):
        """Save measurements to CSV"""
        if not self.measurements:
            return
        
        import csv
        with open(filename, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=["timestamp", "current_bandwidth", "robust_estimate"])
            writer.writeheader()
            writer.writerows(self.measurements)

def test_network_simulator():
    """Test the network simulator functionality"""
    print("Testing Network Simulator...")
    
    config = SystemConfig()
    
    # Test different patterns
    patterns = ["stable", "variable", "congested", "flip"]
    
    for pattern in patterns:
        print(f"\nTesting {pattern} pattern:")
        
        simulator = NetworkSimulator(config, pattern)
        logger = BandwidthLogger()
        
        # Simulate for a few seconds
        start_time = time.time()
        for i in range(10):
            # Measure bandwidth
            measured_bw, upload_time = simulator.measure_bandwidth(1e6)  # 1 Mbit
            robust_estimate = simulator.get_robust_bandwidth_estimate()
            
            logger.log(time.time() - start_time, measured_bw, robust_estimate)
            
            print(f"  Measurement {i+1}: {measured_bw/1e6:.1f} Mbps, "
                  f"Robust estimate: {robust_estimate/1e6:.1f} Mbps, "
                  f"Upload time: {upload_time*1000:.1f} ms")
            
            time.sleep(0.1)  # Small delay
        
        stats = simulator.get_statistics()
        print(f"  Final stats: Current={stats['current_bandwidth_mbps']:.1f} Mbps, "
              f"Robust={stats['robust_estimate_mbps']:.1f} Mbps")

if __name__ == '__main__':
    test_network_simulator()
