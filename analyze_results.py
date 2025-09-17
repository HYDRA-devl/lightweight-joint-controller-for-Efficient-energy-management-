#!/usr/bin/env python3
"""
Analysis and visualization tools for LJC simulation results
"""

import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from typing import Dict, List, Any, Optional
import os
import csv

# Set style for better looking plots
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class LJCAnalyzer:
    """Analyzer for LJC simulation results"""
    
    def __init__(self, results_dir: str = "results"):
        self.results_dir = results_dir
        self.data = {}
        
    def load_results(self, experiment_name: str) -> Dict[str, Any]:
        """Load results from CSV files"""
        summary_file = os.path.join(self.results_dir, f"{experiment_name}_summary.csv")
        
        if not os.path.exists(summary_file):
            print(f"Warning: {summary_file} not found")
            return {}
        
        # Load summary results
        df = pd.read_csv(summary_file)
        
        # Convert to dictionary format
        results = {}
        for _, row in df.iterrows():
            controller = row['controller']
            results[controller] = row.to_dict()
        
        self.data[experiment_name] = results
        print(f"Loaded results for {experiment_name}: {list(results.keys())}")
        
        return results
    
    def create_comparison_plot(self, experiment_name: str, save_path: str = None):
        """Create comparison plots for multiple controllers"""
        if experiment_name not in self.data:
            print(f"No data loaded for {experiment_name}")
            return
        
        results = self.data[experiment_name]
        
        # Extract data for plotting
        controllers = []
        miss_rates = []
        energies = []
        latencies = []
        edps = []
        offload_rates = []
        
        for controller, stats in results.items():
            if 'error' not in stats:
                controllers.append(controller.replace('-', '\n'))
                miss_rates.append(stats.get('miss_rate', 0) * 100)
                energies.append(stats.get('avg_energy_j', 0) * 1000)  # Convert to mJ
                latencies.append(stats.get('avg_latency_s', 0) * 1000)  # Convert to ms
                edps.append(stats.get('edp', 0) * 1000)  # Convert to mJ·s
                offload_rates.append(stats.get('offload_rate', 0) * 100)
        
        if not controllers:
            print("No valid results to plot")
            return
        
        # Create subplot figure
        fig, axes = plt.subplots(2, 3, figsize=(15, 10))
        fig.suptitle(f'LJC Controller Comparison - {experiment_name.title()}', fontsize=16, fontweight='bold')
        
        # Miss Rate
        bars1 = axes[0,0].bar(controllers, miss_rates, color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'])
        axes[0,0].set_title('Deadline Miss Rate (%)')
        axes[0,0].set_ylabel('Miss Rate (%)')
        for i, v in enumerate(miss_rates):
            axes[0,0].text(i, v + 0.1, f'{v:.1f}%', ha='center', va='bottom', fontweight='bold')
        
        # Energy Consumption
        bars2 = axes[0,1].bar(controllers, energies, color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'])
        axes[0,1].set_title('Average Energy Consumption (mJ)')
        axes[0,1].set_ylabel('Energy (mJ)')
        for i, v in enumerate(energies):
            axes[0,1].text(i, v + max(energies)*0.01, f'{v:.2f}', ha='center', va='bottom', fontweight='bold')
        
        # Latency
        bars3 = axes[0,2].bar(controllers, latencies, color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'])
        axes[0,2].set_title('Average Latency (ms)')
        axes[0,2].set_ylabel('Latency (ms)')
        for i, v in enumerate(latencies):
            axes[0,2].text(i, v + max(latencies)*0.01, f'{v:.1f}', ha='center', va='bottom', fontweight='bold')
        
        # EDP (Energy-Delay Product)
        bars4 = axes[1,0].bar(controllers, edps, color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'])
        axes[1,0].set_title('Energy-Delay Product (mJ·s)')
        axes[1,0].set_ylabel('EDP (mJ·s)')
        for i, v in enumerate(edps):
            axes[1,0].text(i, v + max(edps)*0.01, f'{v:.2f}', ha='center', va='bottom', fontweight='bold')
        
        # Offload Rate
        bars5 = axes[1,1].bar(controllers, offload_rates, color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'])
        axes[1,1].set_title('Offload Rate (%)')
        axes[1,1].set_ylabel('Offload Rate (%)')
        for i, v in enumerate(offload_rates):
            axes[1,1].text(i, v + 1, f'{v:.1f}%', ha='center', va='bottom', fontweight='bold')
        
        # Energy vs Latency scatter plot
        axes[1,2].scatter(energies, latencies, s=100, c=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'], alpha=0.7)
        for i, controller in enumerate(controllers):
            axes[1,2].annotate(controller.replace('\n', '-'), (energies[i], latencies[i]), 
                             xytext=(5, 5), textcoords='offset points', fontsize=9)
        axes[1,2].set_xlabel('Energy (mJ)')
        axes[1,2].set_ylabel('Latency (ms)')
        axes[1,2].set_title('Energy vs Latency Trade-off')
        axes[1,2].grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Comparison plot saved to {save_path}")
        else:
            plt.show()
        
        return fig
    
    def create_performance_radar(self, experiment_name: str, save_path: str = None):
        """Create radar chart for performance comparison"""
        if experiment_name not in self.data:
            print(f"No data loaded for {experiment_name}")
            return
        
        results = self.data[experiment_name]
        
        # Prepare data (normalize to 0-1 scale, higher is better)
        controllers = []
        performance_data = []
        
        for controller, stats in results.items():
            if 'error' not in stats:
                controllers.append(controller)
                
                # Normalize metrics (0-1 scale, higher = better)
                # For miss rate and latency: lower is better, so invert
                miss_rate_norm = 1 - min(1, stats.get('miss_rate', 0) / 0.1)  # Cap at 10%
                energy_norm = 1 - min(1, stats.get('avg_energy_j', 0) / 1e-3)  # Cap at 1mJ
                latency_norm = 1 - min(1, stats.get('avg_latency_s', 0) / 1.0)  # Cap at 1s
                
                performance_data.append([miss_rate_norm, energy_norm, latency_norm])
        
        if not controllers:
            return
        
        # Radar chart
        labels = ['Low Miss Rate', 'Low Energy', 'Low Latency']
        angles = np.linspace(0, 2*np.pi, len(labels), endpoint=False).tolist()
        angles += angles[:1]  # Complete the circle
        
        fig, ax = plt.subplots(figsize=(10, 8), subplot_kw=dict(projection='polar'))
        
        colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4']
        
        for i, (controller, data) in enumerate(zip(controllers, performance_data)):
            values = data + data[:1]  # Complete the circle
            ax.plot(angles, values, 'o-', linewidth=2, label=controller, color=colors[i % len(colors)])
            ax.fill(angles, values, alpha=0.25, color=colors[i % len(colors)])
        
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(labels)
        ax.set_ylim(0, 1)
        ax.set_title(f'Performance Comparison - {experiment_name.title()}', pad=20, fontsize=14, fontweight='bold')
        ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.0))
        ax.grid(True)
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Radar plot saved to {save_path}")
        else:
            plt.show()
        
        return fig
    
    def generate_report(self, experiment_name: str, save_path: str = None):
        """Generate a text report of the experiment results"""
        if experiment_name not in self.data:
            print(f"No data loaded for {experiment_name}")
            return
        
        results = self.data[experiment_name]
        
        report_lines = []
        report_lines.append("="*80)
        report_lines.append(f"LJC SIMULATION EXPERIMENT REPORT")
        report_lines.append(f"Experiment: {experiment_name.title()}")
        report_lines.append("="*80)
        
        # Summary table
        report_lines.append("\nPERFORMANCE SUMMARY:")
        report_lines.append("-"*80)
        report_lines.append(f"{'Controller':<15} {'Miss Rate':<12} {'Energy (mJ)':<12} {'Latency (ms)':<12} {'EDP':<12} {'Offload %':<10}")
        report_lines.append("-"*80)
        
        for controller, stats in results.items():
            if 'error' not in stats:
                miss_rate = stats.get('miss_rate', 0) * 100
                energy_mj = stats.get('avg_energy_j', 0) * 1000
                latency_ms = stats.get('avg_latency_s', 0) * 1000
                edp = stats.get('edp', 0) * 1000
                offload_rate = stats.get('offload_rate', 0) * 100
                
                report_lines.append(f"{controller:<15} {miss_rate:>11.2f}% {energy_mj:>11.3f} "
                                  f"{latency_ms:>11.2f} {edp:>11.3f} {offload_rate:>9.1f}%")
        
        # Analysis section
        report_lines.append("\nANALYSIS:")
        report_lines.append("-"*40)
        
        # Find best performers
        valid_results = {k: v for k, v in results.items() if 'error' not in v}
        
        if valid_results:
            # Best energy efficiency
            best_energy = min(valid_results.items(), key=lambda x: x[1].get('avg_energy_j', float('inf')))
            report_lines.append(f"• Most Energy Efficient: {best_energy[0]} ({best_energy[1]['avg_energy_j']*1000:.3f} mJ)")
            
            # Lowest miss rate
            best_reliability = min(valid_results.items(), key=lambda x: x[1].get('miss_rate', float('inf')))
            report_lines.append(f"• Most Reliable: {best_reliability[0]} ({best_reliability[1]['miss_rate']*100:.2f}% miss rate)")
            
            # Best EDP
            best_edp = min(valid_results.items(), key=lambda x: x[1].get('edp', float('inf')))
            report_lines.append(f"• Best Energy-Delay Product: {best_edp[0]} ({best_edp[1]['edp']*1000:.3f} mJ·s)")
            
            # LJC specific analysis
            if 'ljc' in valid_results:
                ljc_stats = valid_results['ljc']
                report_lines.append(f"\nLJC Controller Analysis:")
                report_lines.append(f"• Final λ (deadline penalty): {ljc_stats.get('final_lambda', 0):.3f}")
                report_lines.append(f"• Final p (congestion price): {ljc_stats.get('final_congestion_price', 0):.3f}")
                report_lines.append(f"• Offload rate: {ljc_stats.get('offload_rate', 0)*100:.1f}%")
                
                # Compare to baselines
                if 'local-only' in valid_results:
                    local_energy = valid_results['local-only']['avg_energy_j']
                    ljc_energy = ljc_stats['avg_energy_j']
                    savings = (local_energy - ljc_energy) / local_energy * 100
                    report_lines.append(f"• Energy savings vs Local-Only: {savings:+.1f}%")
        
        # Recommendations
        report_lines.append("\nRECOMMENDATIONS:")
        report_lines.append("-"*20)
        
        if 'ljc' in valid_results:
            ljc_miss_rate = valid_results['ljc']['miss_rate']
            ljc_energy = valid_results['ljc']['avg_energy_j']
            
            if ljc_miss_rate < 0.05:  # Less than 5% miss rate
                report_lines.append("• LJC is maintaining good deadline performance")
            else:
                report_lines.append("• Consider tuning LJC parameters (reduce η_m, increase m*)")
            
            if 'local-only' in valid_results:
                if ljc_energy < valid_results['local-only']['avg_energy_j']:
                    report_lines.append("• LJC is successfully reducing energy consumption")
                else:
                    report_lines.append("• LJC energy consumption is higher than expected - check offload decisions")
        
        report_lines.append("\n" + "="*80)
        
        report_text = "\n".join(report_lines)
        
        if save_path:
            with open(save_path, 'w') as f:
                f.write(report_text)
            print(f"Report saved to {save_path}")
        else:
            print(report_text)
        
        return report_text

def analyze_experiment(experiment_name: str, results_dir: str = "results", plots_dir: str = "plots"):
    """Complete analysis of an experiment"""
    
    # Create analyzer
    analyzer = LJCAnalyzer(results_dir)
    
    # Load results
    results = analyzer.load_results(experiment_name)
    if not results:
        print(f"No results found for {experiment_name}")
        return
    
    # Create output directory
    os.makedirs(plots_dir, exist_ok=True)
    
    # Generate comparison plot
    comparison_path = os.path.join(plots_dir, f"{experiment_name}_comparison.png")
    analyzer.create_comparison_plot(experiment_name, comparison_path)
    
    # Generate radar plot
    radar_path = os.path.join(plots_dir, f"{experiment_name}_radar.png")
    analyzer.create_performance_radar(experiment_name, radar_path)
    
    # Generate report
    report_path = os.path.join(plots_dir, f"{experiment_name}_report.txt")
    analyzer.generate_report(experiment_name, report_path)
    
    print(f"\nAnalysis completed for {experiment_name}:")
    print(f"  Plots: {plots_dir}/")
    print(f"  Report: {report_path}")

def main():
    """Main analysis function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Analyze LJC simulation results')
    parser.add_argument('experiment', help='Experiment name to analyze')
    parser.add_argument('--results-dir', default='results', help='Results directory')
    parser.add_argument('--plots-dir', default='plots', help='Output plots directory')
    
    args = parser.parse_args()
    
    analyze_experiment(args.experiment, args.results_dir, args.plots_dir)

if __name__ == '__main__':
    main()
