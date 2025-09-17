#!/usr/bin/env python3
"""
Setup verification script for LJC Simulation
Run this to check if everything is working correctly
"""

import sys
import os
import importlib

def check_python_version():
    """Check Python version"""
    print("Checking Python version...")
    version = sys.version_info
    print(f"  Python {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 7):
        print("  ❌ Python 3.7+ required")
        return False
    else:
        print("  ✅ Python version OK")
        return True

def check_dependencies():
    """Check required dependencies"""
    print("\nChecking dependencies...")
    required_packages = [
        'numpy',
        'matplotlib', 
        'pandas',
        'seaborn'
    ]
    
    missing = []
    
    for package in required_packages:
        try:
            importlib.import_module(package)
            print(f"  ✅ {package}")
        except ImportError:
            print(f"  ❌ {package} - MISSING")
            missing.append(package)
    
    if missing:
        print(f"\n  Install missing packages with:")
        print(f"  pip install {' '.join(missing)}")
        return False
    
    return True

def check_files():
    """Check if all required files exist"""
    print("\nChecking simulation files...")
    required_files = [
        'core.py',
        'network.py',
        'edge_server.py',
        'ljc_controller.py',
        'task_generator.py',
        'experiment_runner.py',
        'analyze_results.py',
        'test_all.py'
    ]
    
    missing = []
    
    for filename in required_files:
        if os.path.exists(filename):
            print(f"  ✅ {filename}")
        else:
            print(f"  ❌ {filename} - MISSING")
            missing.append(filename)
    
    if missing:
        print(f"\n  Missing files: {', '.join(missing)}")
        return False
    
    return True

def test_imports():
    """Test importing simulation modules"""
    print("\nTesting module imports...")
    modules = [
        'core',
        'network',
        'edge_server',
        'task_generator',
        'ljc_controller',
        'experiment_runner'
    ]
    
    for module_name in modules:
        try:
            module = importlib.import_module(module_name)
            print(f"  ✅ {module_name}")
        except Exception as e:
            print(f"  ❌ {module_name} - ERROR: {e}")
            return False
    
    return True

def quick_functionality_test():
    """Run a quick test of core functionality"""
    print("\nRunning quick functionality test...")
    
    try:
        # Test core components
        from core import SystemConfig, Task
        from network import NetworkSimulator
        from edge_server import EdgeServerSynchronous
        
        # Create system config
        config = SystemConfig()
        config.validate()
        print("  ✅ System configuration")
        
        # Test network simulator
        network = NetworkSimulator(config, "stable")
        bandwidth = network.get_robust_bandwidth_estimate()
        print(f"  ✅ Network simulator (BW: {bandwidth/1e6:.1f} Mbps)")
        
        # Test edge server
        edge = EdgeServerSynchronous(config)
        print("  ✅ Edge server")
        
        # Test task creation
        import time
        task = Task(
            task_id="test",
            arrival_time=time.time(),
            cycles=1e8,
            input_size_bits=1e6,
            deadline_s=0.5
        )
        print("  ✅ Task creation")
        
        # Test task execution
        result = edge.submit_task_sync(task)
        print(f"  ✅ Task execution ({result['compute_time']:.3f}s)")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Functionality test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main verification function"""
    print("="*60)
    print("LJC SIMULATION - SETUP VERIFICATION")
    print("="*60)
    
    all_good = True
    
    # Check Python version
    all_good &= check_python_version()
    
    # Check dependencies
    all_good &= check_dependencies()
    
    # Check files
    all_good &= check_files()
    
    # Test imports
    all_good &= test_imports()
    
    # Quick functionality test
    all_good &= quick_functionality_test()
    
    # Final result
    print("\n" + "="*60)
    if all_good:
        print("🎉 SETUP VERIFICATION PASSED!")
        print("="*60)
        print("\nYour LJC simulation is ready to use!")
        print("\nNext steps:")
        print("1. Run full tests:     python test_all.py")
        print("2. Quick experiment:   python experiment_runner.py --scenario demo --controller all")
        print("3. Use GUI runner:     run_simulation.bat (Windows) or ./run_simulation.sh (Linux/Mac)")
        print("4. Read documentation: README.md")
    else:
        print("❌ SETUP VERIFICATION FAILED!")
        print("="*60)
        print("\nPlease fix the issues above and run this script again.")
        print("If you need help, check the README.md file.")
    
    print("\n" + "="*60)

if __name__ == '__main__':
    main()
