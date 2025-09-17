#!/usr/bin/env python3
"""
Statistical analysis and reproducibility testing for LJC research
"""

import numpy as np
import pandas as pd
from scipy import stats
from experiment_runner import ExperimentRunner
from core import LATENCY_FIRST_SCENARIO, ENERGY_FIRST_SCENARIO
import os
import json
from datetime import datetime

class StatisticalAnalyzer:
    """Statistical analysis for LJC experiments"""
    
    def __init__(self, output_dir="statistical_results"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
    def run_multiple_trials(self, controller, scenario, network_pattern, num_trials=10):
        """Run multiple trials for statistical significance"""
        print(f"Running {num_trials} trials: {controller} on {scenario.name} with {network_pattern}")
        
        runner = ExperimentRunner()
        results = []
        
        for trial in range(num_trials):
            print(f"  Trial {trial + 1}/{num_trials}")
            
            # Use different seeds for each trial
            result = runner.run_single_experiment(
                controller, scenario, network_pattern, seed=42 + trial
            )
            
            results.append({
                'trial': trial + 1,
                'miss_rate': result['miss_rate'],
                'avg_energy_j': result['avg_energy_j'],
                'avg_latency_s': result['avg_latency_s'],
                'edp': result['edp'],
                'offload_rate': result.get('offload_rate', 0),
                'completed_tasks': result['completed_tasks']
            })
        
        return results
    
    def analyze_statistical_significance(self, results_a, results_b, metric='avg_energy_j'):
        """Compare two sets of results for statistical significance"""
        
        values_a = [r[metric] for r in results_a]
        values_b = [r[metric] for r in results_b]
        
        # Descriptive statistics
        stats_a = {
            'mean': np.mean(values_a),
            'std': np.std(values_a),
            'median': np.median(values_a),
            'min': np.min(values_a),
            'max': np.max(values_a)
        }
        
        stats_b = {
            'mean': np.mean(values_b),
            'std': np.std(values_b),
            'median': np.median(values_b),
            'min': np.min(values_b),
            'max': np.max(values_b)
        }
        
        # Statistical tests
        # Two-sample t-test
        t_stat, t_pvalue = stats.ttest_ind(values_a, values_b)
        
        # Mann-Whitney U test (non-parametric)
        u_stat, u_pvalue = stats.mannwhitneyu(values_a, values_b, alternative='two-sided')
        
        # Effect size (Cohen's d)
        pooled_std = np.sqrt(((len(values_a) - 1) * np.var(values_a) + 
                             (len(values_b) - 1) * np.var(values_b)) / 
                            (len(values_a) + len(values_b) - 2))
        cohens_d = (stats_a['mean'] - stats_b['mean']) / pooled_std
        
        return {
            'metric': metric,
            'stats_a': stats_a,
            'stats_b': stats_b,
            'improvement': (stats_b['mean'] - stats_a['mean']) / stats_a['mean'] * 100,
            't_test': {'statistic': t_stat, 'p_value': t_pvalue},
            'mannwhitney_u': {'statistic': u_stat, 'p_value': u_pvalue},
            'effect_size': cohens_d,
            'significant': t_pvalue < 0.05
        }
    
    def confidence_intervals(self, results, metric='avg_energy_j', confidence=0.95):
        """Calculate confidence intervals"""
        values = [r[metric] for r in results]
        
        mean = np.mean(values)
        se = stats.sem(values)  # Standard error
        
        # t-distribution for small samples
        dof = len(values) - 1
        t_critical = stats.t.ppf((1 + confidence) / 2, dof)
        
        ci_lower = mean - t_critical * se
        ci_upper = mean + t_critical * se
        
        return {
            'mean': mean,
            'confidence_level': confidence,
            'ci_lower': ci_lower,
            'ci_upper': ci_upper,
            'margin_error': t_critical * se
        }

def run_statistical_experiments():
    """Run comprehensive statistical experiments"""
    
    analyzer = StatisticalAnalyzer()
    
    print("="*60)
    print("LJC STATISTICAL ANALYSIS")
    print("="*60)
    
    # Main comparison: LJC vs Local-Only
    print("\n1. Statistical Comparison: LJC vs Local-Only")
    print("-" * 50)
    
    ljc_results = analyzer.run_multiple_trials('ljc', LATENCY_FIRST_SCENARIO, 'stable', 10)
    local_results = analyzer.run_multiple_trials('local-only', LATENCY_FIRST_SCENARIO, 'stable', 10)
    
    # Energy analysis
    energy_analysis = analyzer.analyze_statistical_significance(
        local_results, ljc_results, 'avg_energy_j'
    )
    
    print(f"Energy Consumption:")
    print(f"  LJC: {energy_analysis['stats_b']['mean']:.6f} ± {energy_analysis['stats_b']['std']:.6f} J")
    print(f"  Local-Only: {energy_analysis['stats_a']['mean']:.6f} ± {energy_analysis['stats_a']['std']:.6f} J")
    print(f"  Improvement: {energy_analysis['improvement']:.1f}%")
    print(f"  p-value: {energy_analysis['t_test']['p_value']:.6f}")
    print(f"  Significant: {'Yes' if energy_analysis['significant'] else 'No'}")
    print(f"  Effect size (Cohen's d): {energy_analysis['effect_size']:.3f}")
    
    # Latency analysis
    latency_analysis = analyzer.analyze_statistical_significance(
        local_results, ljc_results, 'avg_latency_s'
    )
    
    print(f"\nLatency:")
    print(f"  LJC: {latency_analysis['stats_b']['mean']:.6f} ± {latency_analysis['stats_b']['std']:.6f} s")
    print(f"  Local-Only: {latency_analysis['stats_a']['mean']:.6f} ± {latency_analysis['stats_a']['std']:.6f} s") 
    print(f"  Improvement: {latency_analysis['improvement']:.1f}%")
    print(f"  p-value: {latency_analysis['t_test']['p_value']:.6f}")
    print(f"  Significant: {'Yes' if latency_analysis['significant'] else 'No'}")
    
    # Confidence intervals
    ljc_energy_ci = analyzer.confidence_intervals(ljc_results, 'avg_energy_j')
    print(f"\nLJC Energy 95% CI: [{ljc_energy_ci['ci_lower']:.6f}, {ljc_energy_ci['ci_upper']:.6f}] J")
    
    # Network adaptability test
    print("\n2. Network Adaptability Analysis")
    print("-" * 40)
    
    stable_results = analyzer.run_multiple_trials('ljc', LATENCY_FIRST_SCENARIO, 'stable', 5)
    congested_results = analyzer.run_multiple_trials('ljc', LATENCY_FIRST_SCENARIO, 'congested', 5)
    
    # Offload rate adaptation
    stable_offload = np.mean([r['offload_rate'] for r in stable_results])
    congested_offload = np.mean([r['offload_rate'] for r in congested_results])
    
    print(f"Offload Rate Adaptation:")
    print(f"  Stable network: {stable_offload:.1%}")
    print(f"  Congested network: {congested_offload:.1%}")
    print(f"  Adaptation: {abs(stable_offload - congested_offload):.1%}")
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    results_summary = {
        'timestamp': timestamp,
        'energy_analysis': energy_analysis,
        'latency_analysis': latency_analysis,
        'ljc_energy_ci': ljc_energy_ci,
        'adaptability': {
            'stable_offload_rate': stable_offload,
            'congested_offload_rate': congested_offload
        }
    }
    
    with open(f"{analyzer.output_dir}/statistical_summary_{timestamp}.json", 'w') as f:
        json.dump(results_summary, f, indent=2, default=str)
    
    print(f"\nResults saved to {analyzer.output_dir}/")
    
    return results_summary

if __name__ == '__main__':
    run_statistical_experiments()
