# Phase 2 IoT Campus Demo - PowerShell Script
Write-Host "========================================" -ForegroundColor Green
Write-Host "Phase 2 IoT Campus Demo - Quick Run" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "This will run the lightweight Phase 2 demo" -ForegroundColor Yellow
Write-Host "with 20 nodes (10 MQTT + 10 CoAP)" -ForegroundColor Yellow
Write-Host ""
Write-Host "Press Ctrl+C to stop the demo" -ForegroundColor Red
Write-Host ""
Read-Host "Press Enter to continue..."

Write-Host "Starting Phase 2 Demo..." -ForegroundColor Cyan
python phase2_demo.py

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "Demo Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Check these files for results:" -ForegroundColor Yellow
Write-Host "- demo_performance_report.json" -ForegroundColor White
Write-Host "- phase2_demo.log" -ForegroundColor White
Write-Host ""
Read-Host "Press Enter to exit..."
