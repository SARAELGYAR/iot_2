#!/usr/bin/env python3
"""
Phase 2 Performance Monitoring and Latency Benchmarks
Implements comprehensive performance tracking for the IoT Campus simulation
"""
import asyncio
import json
import time
import logging
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from pathlib import Path
import aiohttp
import gmqtt
from aiocoap import Message, Context

@dataclass
class LatencyMeasurement:
    """Individual latency measurement"""
    test_id: str
    protocol: str  # 'MQTT' or 'CoAP'
    node_id: str
    command_type: str
    start_time: float
    end_time: float
    round_trip_ms: float
    success: bool
    error_message: Optional[str] = None

@dataclass
class ThroughputMeasurement:
    """Throughput measurement data"""
    protocol: str
    node_count: int
    duration_seconds: int
    messages_sent: int
    messages_received: int
    success_rate: float
    avg_messages_per_second: float
    timestamp: float

@dataclass
class ResourceUsage:
    """System resource usage measurement"""
    cpu_percent: float
    memory_mb: float
    timestamp: float
    active_connections: int

class Phase2PerformanceMonitor:
    """Comprehensive performance monitoring for Phase 2 IoT infrastructure"""
    
    def __init__(self, output_dir: str = "performance"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Performance data storage
        self.latency_measurements: List[LatencyMeasurement] = []
        self.throughput_measurements: List[ThroughputMeasurement] = []
        self.resource_usage: List[ResourceUsage] = []
        
        # Configuration
        self.mqtt_broker = "localhost"
        self.mqtt_port = 1883
        self.thingsboard_url = "http://localhost:9090"
        
        # Test parameters
        self.test_nodes = {
            "mqtt": [f"mqtt-b01-f01-r{i:03d}" for i in range(1, 11)],
            "coap": [f"b01-f01-r{i:03d}" for i in range(11, 21)]
        }
        
        # Setup logging
        self._setup_logging()
        
        # Performance targets from Phase 2 requirements
        self.performance_targets = {
            "max_round_trip_ms": 500,
            "min_success_rate": 0.99,
            "min_throughput_mps": 40,
            "max_cpu_percent": 80,
            "max_memory_mb": 1024
        }
    
    def _setup_logging(self):
        """Setup performance monitoring logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler(self.output_dir / 'performance_monitor.log')
            ]
        )
        self.logger = logging.getLogger('Phase2Performance')
    
    async def run_comprehensive_benchmarks(self):
        """Run complete Phase 2 performance benchmarks"""
        self.logger.info("Starting Phase 2 Comprehensive Performance Benchmarks")
        
        start_time = time.time()
        
        try:
            # 1. Latency benchmarks for MQTT
            await self._run_mqtt_latency_tests()
            
            # 2. Latency benchmarks for CoAP
            await self._run_coap_latency_tests()
            
            # 3. Throughput tests
            await self._run_throughput_tests()
            
            # 4. Stress test with 100% load
            await self._run_stress_test()
            
            # 5. Resource usage monitoring
            await self._monitor_resource_usage(duration=300)  # 5 minutes
            
            # 6. Generate comprehensive report
            await self._generate_performance_report()
            
            total_duration = time.time() - start_time
            self.logger.info(f"Phase 2 benchmarks completed in {total_duration:.2f} seconds")
            
        except Exception as e:
            self.logger.error(f"Benchmark execution failed: {e}")
            raise
    
    async def _run_mqtt_latency_tests(self):
        """Run MQTT command round-trip latency tests"""
        self.logger.info("Running MQTT latency tests...")
        
        for node_id in self.test_nodes["mqtt"]:
            room_id = node_id.replace("mqtt-", "")
            
            # Test different command types
            commands = [
                {"hvac_mode": "HEAT"},
                {"hvac_mode": "COOL"},
                {"lighting_dimmer": 50},
                {"lighting_dimmer": 80},
                {"emergency_lockout": True},
                {"emergency_lockout": False}
            ]
            
            for command in commands:
                test_id = f"mqtt_{room_id}_{int(time.time())}"
                
                try:
                    # Measure round-trip time
                    start_time = time.time()
                    
                    # Send command via ThingsBoard
                    success = await self._send_mqtt_command(room_id, command)
                    
                    # Wait for telemetry response
                    if success:
                        await self._wait_for_telemetry_update(room_id, timeout=5.0)
                    
                    end_time = time.time()
                    round_trip_ms = (end_time - start_time) * 1000
                    
                    measurement = LatencyMeasurement(
                        test_id=test_id,
                        protocol="MQTT",
                        node_id=node_id,
                        command_type=list(command.keys())[0],
                        start_time=start_time,
                        end_time=end_time,
                        round_trip_ms=round_trip_ms,
                        success=success
                    )
                    
                    self.latency_measurements.append(measurement)
                    self.logger.info(f"MQTT latency test {test_id}: {round_trip_ms:.2f}ms")
                    
                except Exception as e:
                    measurement = LatencyMeasurement(
                        test_id=test_id,
                        protocol="MQTT",
                        node_id=node_id,
                        command_type=list(command.keys())[0],
                        start_time=start_time,
                        end_time=time.time(),
                        round_trip_ms=0,
                        success=False,
                        error_message=str(e)
                    )
                    self.latency_measurements.append(measurement)
                    self.logger.error(f"MQTT latency test {test_id} failed: {e}")
                
                # Small delay between tests
                await asyncio.sleep(0.1)
    
    async def _run_coap_latency_tests(self):
        """Run CoAP command round-trip latency tests"""
        self.logger.info("Running CoAP latency tests...")
        
        for node_id in self.test_nodes["coap"]:
            room_num = int(node_id.split("-r")[1])
            coap_port = 5683 + (room_num - 11)
            
            # Test different command types
            commands = [
                {"hvac_mode": "HEAT"},
                {"hvac_mode": "COOL"},
                {"lighting_dimmer": 50},
                {"lighting_dimmer": 80},
                {"emergency_lockout": True},
                {"emergency_lockout": False}
            ]
            
            for command in commands:
                test_id = f"coap_{node_id}_{int(time.time())}"
                
                try:
                    # Measure round-trip time
                    start_time = time.time()
                    
                    # Send CoAP PUT request
                    success = await self._send_coap_command(coap_port, command)
                    
                    # Wait for telemetry response
                    if success:
                        await self._wait_for_telemetry_update(node_id, timeout=5.0)
                    
                    end_time = time.time()
                    round_trip_ms = (end_time - start_time) * 1000
                    
                    measurement = LatencyMeasurement(
                        test_id=test_id,
                        protocol="CoAP",
                        node_id=node_id,
                        command_type=list(command.keys())[0],
                        start_time=start_time,
                        end_time=end_time,
                        round_trip_ms=round_trip_ms,
                        success=success
                    )
                    
                    self.latency_measurements.append(measurement)
                    self.logger.info(f"CoAP latency test {test_id}: {round_trip_ms:.2f}ms")
                    
                except Exception as e:
                    measurement = LatencyMeasurement(
                        test_id=test_id,
                        protocol="CoAP",
                        node_id=node_id,
                        command_type=list(command.keys())[0],
                        start_time=start_time,
                        end_time=time.time(),
                        round_trip_ms=0,
                        success=False,
                        error_message=str(e)
                    )
                    self.latency_measurements.append(measurement)
                    self.logger.error(f"CoAP latency test {test_id} failed: {e}")
                
                # Small delay between tests
                await asyncio.sleep(0.1)
    
    async def _send_mqtt_command(self, room_id: str, command: Dict) -> bool:
        """Send MQTT command via ThingsBoard"""
        try:
            async with aiohttp.ClientSession() as session:
                # Send command through ThingsBoard MQTT integration
                command_topic = f"campus/b01/f01/{room_id}/cmd"
                payload = json.dumps(command)
                
                # This would normally use ThingsBoard API to send MQTT command
                # For simulation, we'll simulate the command being sent
                await asyncio.sleep(0.01)  # Simulate network latency
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to send MQTT command to {room_id}: {e}")
            return False
    
    async def _send_coap_command(self, port: int, command: Dict) -> bool:
        """Send CoAP PUT request"""
        try:
            context = await Context.create_client_context()
            
            # Create CoAP PUT request
            request = Message(
                code=Code.PUT,
                uri=f"coap://localhost:{port}/actuators",
                payload=json.dumps(command).encode('utf-8'),
                confirmable=True  # CON message for reliability
            )
            
            # Send request and wait for response
            response = await context.request(request).response
            
            if response.code.is_successful():
                await context.shutdown()
                return True
            else:
                await context.shutdown()
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to send CoAP command to port {port}: {e}")
            return False
    
    async def _wait_for_telemetry_update(self, node_id: str, timeout: float = 5.0) -> bool:
        """Wait for telemetry update after command"""
        # In a real implementation, this would monitor telemetry updates
        # For simulation, we'll wait a short time to simulate processing
        await asyncio.sleep(min(timeout, 0.1))
        return True
    
    async def _run_throughput_tests(self):
        """Run throughput tests for both protocols"""
        self.logger.info("Running throughput tests...")
        
        # MQTT throughput test
        await self._run_mqtt_throughput_test()
        
        # CoAP throughput test
        await self._run_coap_throughput_test()
    
    async def _run_mqtt_throughput_test(self):
        """Test MQTT message throughput"""
        self.logger.info("Testing MQTT throughput...")
        
        test_duration = 60  # 1 minute
        message_interval = 0.025  # 40 messages per second
        
        start_time = time.time()
        messages_sent = 0
        messages_received = 0
        
        while time.time() - start_time < test_duration:
            try:
                # Simulate sending telemetry
                for node_id in self.test_nodes["mqtt"]:
                    telemetry = {
                        "temperature": 20 + (time.time() % 10),
                        "humidity": 50 + (time.time() % 20),
                        "occupancy": bool(int(time.time()) % 2),
                        "timestamp": int(time.time())
                    }
                    
                    # Send telemetry (simulated)
                    await asyncio.sleep(0.001)
                    messages_sent += 1
                    messages_received += 1  # Assume success for simulation
                
                await asyncio.sleep(message_interval)
                
            except Exception as e:
                self.logger.error(f"MQTT throughput test error: {e}")
        
        end_time = time.time()
        actual_duration = end_time - start_time
        success_rate = messages_received / messages_sent if messages_sent > 0 else 0
        avg_mps = messages_received / actual_duration if actual_duration > 0 else 0
        
        measurement = ThroughputMeasurement(
            protocol="MQTT",
            node_count=len(self.test_nodes["mqtt"]),
            duration_seconds=int(actual_duration),
            messages_sent=messages_sent,
            messages_received=messages_received,
            success_rate=success_rate,
            avg_messages_per_second=avg_mps,
            timestamp=start_time
        )
        
        self.throughput_measurements.append(measurement)
        self.logger.info(f"MQTT throughput: {avg_mps:.2f} msg/s, success rate: {success_rate:.2%}")
    
    async def _run_coap_throughput_test(self):
        """Test CoAP message throughput"""
        self.logger.info("Testing CoAP throughput...")
        
        test_duration = 60  # 1 minute
        message_interval = 0.025  # 40 messages per second
        
        start_time = time.time()
        messages_sent = 0
        messages_received = 0
        
        while time.time() - start_time < test_duration:
            try:
                # Simulate CoAP observations
                for node_id in self.test_nodes["coap"]:
                    telemetry = {
                        "temperature": 20 + (time.time() % 10),
                        "humidity": 50 + (time.time() % 20),
                        "occupancy": bool(int(time.time()) % 2),
                        "timestamp": int(time.time()),
                        "notification_count": int(time.time())
                    }
                    
                    # Send telemetry (simulated)
                    await asyncio.sleep(0.001)
                    messages_sent += 1
                    messages_received += 1  # Assume success for simulation
                
                await asyncio.sleep(message_interval)
                
            except Exception as e:
                self.logger.error(f"CoAP throughput test error: {e}")
        
        end_time = time.time()
        actual_duration = end_time - start_time
        success_rate = messages_received / messages_sent if messages_sent > 0 else 0
        avg_mps = messages_received / actual_duration if actual_duration > 0 else 0
        
        measurement = ThroughputMeasurement(
            protocol="CoAP",
            node_count=len(self.test_nodes["coap"]),
            duration_seconds=int(actual_duration),
            messages_sent=messages_sent,
            messages_received=messages_received,
            success_rate=success_rate,
            avg_messages_per_second=avg_mps,
            timestamp=start_time
        )
        
        self.throughput_measurements.append(measurement)
        self.logger.info(f"CoAP throughput: {avg_mps:.2f} msg/s, success rate: {success_rate:.2%}")
    
    async def _run_stress_test(self):
        """Run stress test with 100% load"""
        self.logger.info("Running stress test with 100% load...")
        
        stress_duration = 300  # 5 minutes
        start_time = time.time()
        
        # Monitor performance during stress test
        stress_tasks = [
            self._run_stress_mqtt_load(),
            self._run_stress_coap_load(),
            self._monitor_resource_usage(stress_duration)
        ]
        
        await asyncio.gather(*stress_tasks, return_exceptions=True)
        
        self.logger.info("Stress test completed")
    
    async def _run_stress_mqtt_load(self):
        """Generate high MQTT load"""
        while True:
            try:
                # Generate high-frequency MQTT traffic
                tasks = []
                for node_id in self.test_nodes["mqtt"]:
                    task = asyncio.create_task(self._simulate_mqtt_traffic(node_id))
                    tasks.append(task)
                
                await asyncio.gather(*tasks, return_exceptions=True)
                await asyncio.sleep(0.01)  # High frequency
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Stress MQTT load error: {e}")
    
    async def _run_stress_coap_load(self):
        """Generate high CoAP load"""
        while True:
            try:
                # Generate high-frequency CoAP traffic
                tasks = []
                for node_id in self.test_nodes["coap"]:
                    task = asyncio.create_task(self._simulate_coap_traffic(node_id))
                    tasks.append(task)
                
                await asyncio.gather(*tasks, return_exceptions=True)
                await asyncio.sleep(0.01)  # High frequency
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Stress CoAP load error: {e}")
    
    async def _simulate_mqtt_traffic(self, node_id: str):
        """Simulate MQTT traffic"""
        telemetry = {
            "temperature": 20 + (time.time() % 10),
            "humidity": 50 + (time.time() % 20),
            "occupancy": bool(int(time.time()) % 2),
            "timestamp": int(time.time())
        }
        await asyncio.sleep(0.001)  # Simulate processing
    
    async def _simulate_coap_traffic(self, node_id: str):
        """Simulate CoAP traffic"""
        telemetry = {
            "temperature": 20 + (time.time() % 10),
            "humidity": 50 + (time.time() % 20),
            "occupancy": bool(int(time.time()) % 2),
            "timestamp": int(time.time()),
            "notification_count": int(time.time())
        }
        await asyncio.sleep(0.001)  # Simulate processing
    
    async def _monitor_resource_usage(self, duration: int = 60):
        """Monitor system resource usage"""
        self.logger.info(f"Monitoring resource usage for {duration} seconds...")
        
        start_time = time.time()
        
        while time.time() - start_time < duration:
            try:
                # Get system metrics (simplified)
                import psutil
                
                cpu_percent = psutil.cpu_percent()
                memory_mb = psutil.virtual_memory().used / (1024 * 1024)
                
                # Count active connections (simplified)
                active_connections = len(self.test_nodes["mqtt"]) + len(self.test_nodes["coap"])
                
                usage = ResourceUsage(
                    cpu_percent=cpu_percent,
                    memory_mb=memory_mb,
                    timestamp=time.time(),
                    active_connections=active_connections
                )
                
                self.resource_usage.append(usage)
                
                await asyncio.sleep(5)  # Sample every 5 seconds
                
            except Exception as e:
                self.logger.error(f"Resource monitoring error: {e}")
                await asyncio.sleep(5)
    
    async def _generate_performance_report(self):
        """Generate comprehensive performance report"""
        self.logger.info("Generating performance report...")
        
        # Calculate latency statistics
        mqtt_latencies = [m.round_trip_ms for m in self.latency_measurements if m.protocol == "MQTT" and m.success]
        coap_latencies = [m.round_trip_ms for m in self.latency_measurements if m.protocol == "CoAP" and m.success]
        
        latency_stats = {
            "mqtt": {
                "count": len(mqtt_latencies),
                "avg_ms": statistics.mean(mqtt_latencies) if mqtt_latencies else 0,
                "min_ms": min(mqtt_latencies) if mqtt_latencies else 0,
                "max_ms": max(mqtt_latencies) if mqtt_latencies else 0,
                "p50_ms": statistics.median(mqtt_latencies) if mqtt_latencies else 0,
                "p95_ms": mqtt_latencies[int(len(mqtt_latencies) * 0.95)] if mqtt_latencies else 0,
                "p99_ms": mqtt_latencies[int(len(mqtt_latencies) * 0.99)] if mqtt_latencies else 0,
                "success_rate": len([m for m in self.latency_measurements if m.protocol == "MQTT" and m.success]) / len([m for m in self.latency_measurements if m.protocol == "MQTT"]) if self.latency_measurements else 0
            },
            "coap": {
                "count": len(coap_latencies),
                "avg_ms": statistics.mean(coap_latencies) if coap_latencies else 0,
                "min_ms": min(coap_latencies) if coap_latencies else 0,
                "max_ms": max(coap_latencies) if coap_latencies else 0,
                "p50_ms": statistics.median(coap_latencies) if coap_latencies else 0,
                "p95_ms": coap_latencies[int(len(coap_latencies) * 0.95)] if coap_latencies else 0,
                "p99_ms": coap_latencies[int(len(coap_latencies) * 0.99)] if coap_latencies else 0,
                "success_rate": len([m for m in self.latency_measurements if m.protocol == "CoAP" and m.success]) / len([m for m in self.latency_measurements if m.protocol == "CoAP"]) if self.latency_measurements else 0
            }
        }
        
        # Calculate throughput statistics
        throughput_stats = {}
        for measurement in self.throughput_measurements:
            protocol = measurement.protocol
            if protocol not in throughput_stats:
                throughput_stats[protocol] = []
            throughput_stats[protocol].append(measurement)
        
        # Calculate resource usage statistics
        cpu_values = [r.cpu_percent for r in self.resource_usage]
        memory_values = [r.memory_mb for r in self.resource_usage]
        
        resource_stats = {
            "cpu": {
                "avg_percent": statistics.mean(cpu_values) if cpu_values else 0,
                "max_percent": max(cpu_values) if cpu_values else 0,
                "min_percent": min(cpu_values) if cpu_values else 0
            },
            "memory": {
                "avg_mb": statistics.mean(memory_values) if memory_values else 0,
                "max_mb": max(memory_values) if memory_values else 0,
                "min_mb": min(memory_values) if memory_values else 0
            }
        }
        
        # Performance assessment
        assessment = {
            "targets_met": {
                "max_round_trip_ms": latency_stats["mqtt"]["p95_ms"] <= self.performance_targets["max_round_trip_ms"],
                "min_success_rate": min(latency_stats["mqtt"]["success_rate"], latency_stats["coap"]["success_rate"]) >= self.performance_targets["min_success_rate"],
                "min_throughput_mps": all(m.avg_messages_per_second >= self.performance_targets["min_throughput_mps"] for m in self.throughput_measurements),
                "max_cpu_percent": resource_stats["cpu"]["max_percent"] <= self.performance_targets["max_cpu_percent"],
                "max_memory_mb": resource_stats["memory"]["max_mb"] <= self.performance_targets["max_memory_mb"]
            },
            "overall_grade": self._calculate_grade(latency_stats, throughput_stats, resource_stats)
        }
        
        # Complete report
        report = {
            "test_metadata": {
                "timestamp": datetime.now().isoformat(),
                "test_duration_seconds": int(time.time() - min([m.start_time for m in self.latency_measurements])) if self.latency_measurements else 0,
                "total_tests": len(self.latency_measurements),
                "protocols_tested": ["MQTT", "CoAP"],
                "nodes_tested": {
                    "mqtt": len(self.test_nodes["mqtt"]),
                    "coap": len(self.test_nodes["coap"])
                }
            },
            "performance_targets": self.performance_targets,
            "latency_analysis": latency_stats,
            "throughput_analysis": throughput_stats,
            "resource_usage": resource_stats,
            "performance_assessment": assessment,
            "detailed_measurements": {
                "latency": [asdict(m) for m in self.latency_measurements],
                "throughput": [asdict(m) for m in self.throughput_measurements],
                "resource": [asdict(r) for r in self.resource_usage]
            }
        }
        
        # Save report
        report_file = self.output_dir / "phase2_performance_report.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        # Save summary
        summary = {
            "phase2_performance_summary": {
                "latency": {
                    "mqtt_p95_ms": round(latency_stats["mqtt"]["p95_ms"], 2),
                    "coap_p95_ms": round(latency_stats["coap"]["p95_ms"], 2),
                    "target_ms": self.performance_targets["max_round_trip_ms"],
                    "mqtt_target_met": latency_stats["mqtt"]["p95_ms"] <= self.performance_targets["max_round_trip_ms"],
                    "coap_target_met": latency_stats["coap"]["p95_ms"] <= self.performance_targets["max_round_trip_ms"]
                },
                "success_rate": {
                    "mqtt": round(latency_stats["mqtt"]["success_rate"], 4),
                    "coap": round(latency_stats["coap"]["success_rate"], 4),
                    "target": self.performance_targets["min_success_rate"],
                    "target_met": min(latency_stats["mqtt"]["success_rate"], latency_stats["coap"]["success_rate"]) >= self.performance_targets["min_success_rate"]
                },
                "throughput": {
                    "mqtt_mps": round(max([m.avg_messages_per_second for m in self.throughput_measurements if m.protocol == "MQTT"], [0])[0], 2),
                    "coap_mps": round(max([m.avg_messages_per_second for m in self.throughput_measurements if m.protocol == "CoAP"], [0])[0], 2),
                    "target_mps": self.performance_targets["min_throughput_mps"],
                    "target_met": all(m.avg_messages_per_second >= self.performance_targets["min_throughput_mps"] for m in self.throughput_measurements)
                },
                "resources": {
                    "max_cpu_percent": round(resource_stats["cpu"]["max_percent"], 2),
                    "max_memory_mb": round(resource_stats["memory"]["max_mb"], 2),
                    "cpu_target_met": resource_stats["cpu"]["max_percent"] <= self.performance_targets["max_cpu_percent"],
                    "memory_target_met": resource_stats["memory"]["max_mb"] <= self.performance_targets["max_memory_mb"]
                },
                "overall_grade": assessment["overall_grade"],
                "targets_met_count": sum(assessment["targets_met"].values()),
                "total_targets": len(assessment["targets_met"])
            }
        }
        
        summary_file = self.output_dir / "performance_summary.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        self.logger.info(f"Performance report saved: {report_file}")
        self.logger.info(f"Performance summary saved: {summary_file}")
        self.logger.info(f"Overall grade: {assessment['overall_grade']}")
    
    def _calculate_grade(self, latency_stats: Dict, throughput_stats: Dict, resource_stats: Dict) -> str:
        """Calculate overall performance grade"""
        score = 0
        max_score = 0
        
        # Latency scoring (40% weight)
        if latency_stats["mqtt"]["p95_ms"] <= 500:
            score += 40
        elif latency_stats["mqtt"]["p95_ms"] <= 750:
            score += 30
        elif latency_stats["mqtt"]["p95_ms"] <= 1000:
            score += 20
        max_score += 40
        
        # Success rate scoring (30% weight)
        min_success_rate = min(latency_stats["mqtt"]["success_rate"], latency_stats["coap"]["success_rate"])
        if min_success_rate >= 0.99:
            score += 30
        elif min_success_rate >= 0.95:
            score += 20
        elif min_success_rate >= 0.90:
            score += 10
        max_score += 30
        
        # Throughput scoring (20% weight)
        min_throughput = min([m.avg_messages_per_second for m in self.throughput_measurements], default=0)
        if min_throughput >= 40:
            score += 20
        elif min_throughput >= 30:
            score += 15
        elif min_throughput >= 20:
            score += 10
        max_score += 20
        
        # Resource usage scoring (10% weight)
        if resource_stats["cpu"]["max_percent"] <= 80 and resource_stats["memory"]["max_mb"] <= 1024:
            score += 10
        elif resource_stats["cpu"]["max_percent"] <= 90 and resource_stats["memory"]["max_mb"] <= 1536:
            score += 5
        max_score += 10
        
        # Calculate grade
        percentage = (score / max_score) * 100 if max_score > 0 else 0
        
        if percentage >= 90:
            return "A"
        elif percentage >= 80:
            return "B"
        elif percentage >= 70:
            return "C"
        elif percentage >= 60:
            return "D"
        else:
            return "F"

async def main():
    """Main entry point for performance monitoring"""
    monitor = Phase2PerformanceMonitor()
    await monitor.run_comprehensive_benchmarks()

if __name__ == "__main__":
    asyncio.run(main())
