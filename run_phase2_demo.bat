@echo off
echo ========================================
echo Phase 2 IoT Campus Demo - Quick Run
echo ========================================
echo.
echo This will run the lightweight Phase 2 demo
echo with 20 nodes (10 MQTT + 10 CoAP)
echo.
echo Press Ctrl+C to stop the demo
echo.
pause

echo Starting Phase 2 Demo...
python phase2_demo.py

echo.
echo ========================================
echo Demo Complete!
echo ========================================
echo.
echo Check these files for results:
echo - demo_performance_report.json
echo - phase2_demo.log
echo.
pause
