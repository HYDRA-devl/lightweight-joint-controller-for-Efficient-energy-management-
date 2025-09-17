#!/usr/bin/env python3
"""
Parameter sensitivity analysis for LJC research
"""

from core import SystemConfig, LATENCY_FIRST_SCENARIO
from experiment_runner import ExperimentRunner
import numpy as np

def test_parameter_sensitivity():
    """Test how sensitive LJC is to different parameter values"""
    
    base_config = SystemConfig()
    runner = ExperimentRunner()
    results = []
    
    # Test different target miss rates
    miss_rates = [0.005, 0.01, 0.02, 0.05]  # 0.5%, 1%, 2%, 5%
    print("Testing target miss rate sensitivity...")
    
    for m_target in miss_rates:
        config = SystemConfig()
        config.m_target = m_target
        
        test_runner = ExperimentRunner(config)
        result = test_runner.run_single_experiment(
            'ljc', LATENCY_FIRST_SCENARIO, 'variable', seed=42
        )
        
        results.append({
            'parameter': 'm_target',
            'value': m_target,
            'miss_rate': result['miss_rate'],
            'offload_rate': result['offload_rate'],
            'avg_energy_j': result['avg_energy_j'],
            'final_lambda': result['final_lambda']
        })
        
        print(f"  m*={m_target:.1%}: miss_rate={result['miss_rate']:.1%}, "
              f"λ_final={result['final_lambda']:.3f}")
    
    # Test different feedback step sizes
    step_sizes = [0.05, 0.1, 0.2, 0.3]
    print("\nTesting feedback step size sensitivity...")
    
    for eta in step_sizes:
        config = SystemConfig()
        config.eta_m = eta
        config.eta_w = eta
        
        test_runner = ExperimentRunner(config)
        result = test_runner.run_single_experiment(
            'ljc', LATENCY_FIRST_SCENARIO, 'flip', seed=42
        )
        
        results.append({
            'parameter': 'eta',
            'value': eta,
            'miss_rate': result['miss_rate'],
            'offload_rate': result['offload_rate'], 
            'avg_energy_j': result['avg_energy_j'],
            'final_lambda': result['final_lambda']
        })
        
        print(f"  η={eta}: miss_rate={result['miss_rate']:.1%}, "
              f"offload_rate={result['offload_rate']:.1%}")
    
    # Test different bandwidth quantiles
    quantiles = [0.1, 0.2, 0.3, 0.5]  # 10th, 20th, 30th, 50th percentile
    print("\nTesting bandwidth quantile sensitivity...")
    
    for q in quantiles:
        config = SystemConfig()
        config.bandwidth_quantile = q
        
        test_runner = ExperimentRunner(config)
        result = test_runner.run_single_experiment(
            'ljc', LATENCY_FIRST_SCENARIO, 'variable', seed=42
        )
        
        print(f"  q={q}: offload_rate={result['offload_rate']:.1%}, "
              f"energy={result['avg_energy_j']:.4f}J")
    
    return results

if __name__ == '__main__':
    test_parameter_sensitivity()
