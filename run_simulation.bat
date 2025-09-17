@echo off
echo ===============================================
echo     LJC Simulation - Windows Runner
echo ===============================================
echo.

:menu
echo Select an option:
echo.
echo 1. Install Dependencies  
echo 2. Run Component Tests
echo 3. Quick Demo Experiment
echo 4. Run Latency-First Scenario
echo 5. Run Energy-First Scenario  
echo 6. Analyze Results
echo 7. Help/Usage
echo 8. Exit
echo.
set /p choice="Enter your choice (1-8): "

if "%choice%"=="1" goto install
if "%choice%"=="2" goto test
if "%choice%"=="3" goto demo
if "%choice%"=="4" goto latency
if "%choice%"=="5" goto energy  
if "%choice%"=="6" goto analyze
if "%choice%"=="7" goto help
if "%choice%"=="8" goto exit
echo Invalid choice. Please try again.
goto menu

:install
echo.
echo Installing Python dependencies...
python -m pip install --upgrade pip
python -m pip install numpy matplotlib pandas seaborn
echo.
echo Dependencies installed!
pause
goto menu

:test
echo.
echo Running component tests...
python test_all.py
echo.
pause
goto menu

:demo
echo.
echo Running quick demo experiment...
python experiment_runner.py --scenario demo --controller all --output-dir results
echo.
echo Demo completed! Results saved in results/
pause
goto menu

:latency
echo.
echo Running latency-first scenario...
python experiment_runner.py --scenario latency-first --controller all --output-dir results
echo.
echo Latency-first experiment completed!
pause
goto menu

:energy
echo.
echo Running energy-first scenario...
python experiment_runner.py --scenario energy-first --controller all --output-dir results  
echo.
echo Energy-first experiment completed!
pause
goto menu

:analyze
echo.
echo Available experiments to analyze:
echo.
dir /b results\*_summary.csv 2>nul | find "_summary.csv" > temp_list.txt
if %errorlevel%==0 (
    for /f "tokens=1 delims=_" %%i in (temp_list.txt) do echo   %%i
    del temp_list.txt
    echo.
    set /p exp_name="Enter experiment name to analyze: "
    echo.
    echo Analyzing !exp_name!...
    python analyze_results.py !exp_name! --plots-dir plots
) else (
    echo No experiment results found in results/ directory.
    echo Run an experiment first (options 3-5).
)
echo.
pause
goto menu

:help
echo.
echo ===============================================
echo              LJC Simulation Help
echo ===============================================
echo.
echo This simulation implements the Lightweight Joint Controller
echo algorithm for mobile edge computing research.
echo.
echo Quick Start:
echo   1. Install Dependencies (option 1)
echo   2. Run Component Tests (option 2)  
echo   3. Try Quick Demo (option 3)
echo.
echo Scenarios:
echo   - Demo: Quick 30-second test
echo   - Latency-First: Tight deadlines, high pressure
echo   - Energy-First: Focus on energy optimization
echo.
echo Controllers:
echo   - LJC: Smart offloading with feedback control
echo   - Local-Only: Always execute on device
echo   - Edge-Only: Always offload to edge
echo   - Offload-If-Miss: Offload only when necessary
echo.
echo Files are saved in:
echo   - results/     Experiment data and summaries
echo   - plots/       Generated visualizations and reports
echo.
echo For advanced usage, see README.md or run commands manually:
echo   python experiment_runner.py --help
echo   python analyze_results.py --help
echo.
pause
goto menu

:exit
echo.
echo Thanks for using LJC Simulation!
echo.
pause
exit

:error
echo.
echo An error occurred. Make sure Python is installed and accessible.
echo Try running 'python --version' to check your Python installation.
echo.
pause
goto menu
