#!/usr/bin/env python3
"""
Phase 2 World Engine - Enterprise IoT Campus Simulation
Implements 100 MQTT nodes + 100 CoAP nodes with asyncio, QoS 2, TLS/DTLS, and observability
"""
import asyncio
import json
import logging
import time
import random
import signal
import sys
from typing import Dict, List, Optional
from dataclasses import dataclass
from pathlib import Path

# Import Phase 2 components
from phase2_mqtt_client import create_mqtt_client, EnhancedMQTTClient
from phase2_coap_server import create_coap_node, EnhancedCoAPNode
from room import Room

# Configuration constants
NUM_FLOORS = 10
ROOMS_PER_FLOOR = 20
MQTT_ROOMS_PER_FLOOR = 10  # 10 MQTT rooms per floor = 100 total
COAP_ROOMS_PER_FLOOR = 10  # 10 CoAP rooms per floor = 100 total
TICK_INTERVAL = 5  # seconds
HEARTBEAT_INTERVAL = 30  # seconds
PERFORMANCE_REPORT_INTERVAL = 60  # seconds

@dataclass
class NodeMetrics:
    """Metrics for tracking node performance"""
    node_id: str
    node_type: str  # 'mqtt' or 'coap'
    floor: str
    room: str
    start_time: float
    messages_sent: int = 0
    messages_received: int = 0
    errors: int = 0
    last_activity: float = 0
    status: str = "starting"

class Phase2WorldEngine:
    """Enterprise-grade IoT Campus simulation engine"""
    
    def __init__(self, config_file: Optional[str] = None):
        self.config = self._load_config(config_file)
        self.nodes: Dict[str, Dict] = {}  # node_id -> node_info
        self.metrics: Dict[str, NodeMetrics] = {}
        self.running = False
        self.start_time = None
        
        # Performance tracking
        self.total_messages_sent = 0
        self.total_messages_received = 0
        self.total_errors = 0
        
        # Setup logging
        self._setup_logging()
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _load_config(self, config_file: Optional[str]) -> Dict:
        """Load configuration from file or use defaults"""
        default_config = {
            'num_floors': NUM_FLOORS,
            'rooms_per_floor': ROOMS_PER_FLOOR,
            'mqtt_rooms_per_floor': MQTT_ROOMS_PER_FLOOR,
            'coap_rooms_per_floor': COAP_ROOMS_PER_FLOOR,
            'tick_interval': TICK_INTERVAL,
            'heartbeat_interval': HEARTBEAT_INTERVAL,
            'performance_report_interval': PERFORMANCE_REPORT_INTERVAL,
            'mqtt_broker': 'localhost',
            'mqtt_port': 1883,
            'mqtt_tls_port': 8883,
            'coap_base_port': 5683,
            'use_tls': True,
            'use_dtls': False,  # Set to True for production
            'enable_performance_monitoring': True
        }
        
        if config_file and Path(config_file).exists():
            try:
                with open(config_file, 'r') as f:
                    user_config = json.load(f)
                default_config.update(user_config)
                logging.info(f"Loaded configuration from {config_file}")
            except Exception as e:
                logging.warning(f"Failed to load config file {config_file}: {e}")
        
        return default_config
    
    def _setup_logging(self):
        """Setup comprehensive logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler('phase2_simulation.log')
            ]
        )
        
        # Set specific logger levels
        logging.getLogger('gmqtt').setLevel(logging.WARNING)
        logging.getLogger('aiocoap').setLevel(logging.WARNING)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logging.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.running = False
    
    def generate_room_id(self, building_id: str, floor_num: int, room_num: int) -> str:
        """Generate standardized room ID"""
        return f"{building_id}-f{floor_num:02d}-r{room_num:03d}"
    
    async def start_simulation(self):
        """Start the complete Phase 2 simulation"""
        logging.info("Starting Phase 2 IoT Campus Simulation")
        logging.info(f"Configuration: {self.config['num_floors']} floors, {self.config['rooms_per_floor']} rooms per floor")
        logging.info(f"MQTT nodes: {self.config['num_floors'] * self.config['mqtt_rooms_per_floor']}")
        logging.info(f"CoAP nodes: {self.config['num_floors'] * self.config['coap_rooms_per_floor']}")
        
        self.running = True
        self.start_time = time.time()
        
        try:
            # Create all nodes
            await self._create_all_nodes()
            
            # Start all nodes
            await self._start_all_nodes()
            
            # Start background tasks
            tasks = [
                asyncio.create_task(self._heartbeat_loop()),
                asyncio.create_task(self._performance_monitoring_loop()),
                asyncio.create_task(self._simulation_loop())
            ]
            
            # Wait for all tasks
            await asyncio.gather(*tasks, return_exceptions=True)
            
        except Exception as e:
            logging.error(f"Simulation error: {e}")
        finally:
            await self._shutdown_gracefully()
    
    async def _create_all_nodes(self):
        """Create all MQTT and CoAP nodes"""
        node_counter = 0
        coap_port_counter = 0
        
        for floor in range(1, self.config['num_floors'] + 1):
            floor_str = f"{floor:02d}"
            
            for room in range(1, self.config['rooms_per_floor'] + 1):
                room_id = self.generate_room_id("b01", floor, room)
                room_obj = Room(room_id)
                
                # Determine node type
                if room <= self.config['mqtt_rooms_per_floor']:
                    # Create MQTT node
                    mqtt_client = create_mqtt_client(
                        room_id=room_id,
                        floor_num=floor_str,
                        use_tls=self.config['use_tls']
                    )
                    
                    self.nodes[room_id] = {
                        'type': 'mqtt',
                        'room': room_obj,
                        'client': mqtt_client,
                        'floor': floor_str,
                        'room_num': room
                    }
                    
                    logging.info(f"Created MQTT node: {room_id}")
                    
                else:
                    # Calculate unique port for this CoAP node
                    # CoAP nodes start from room 11, so port = 5683 + (room - 11) + floor_offset
                    room_offset = room - self.config['mqtt_rooms_per_floor'] - 1  # 0-based for CoAP rooms
                    floor_offset = (floor - 1) * self.config['coap_rooms_per_floor']  # Offset per floor
                    unique_port = 5683 + floor_offset + room_offset
                    
                    coap_node = create_coap_node(
                        room=room_obj,
                        port_offset=unique_port - 5683,  # Pass offset from base port
                        use_dtls=self.config['use_dtls']
                    )
                    
                    self.nodes[room_id] = {
                        'type': 'coap',
                        'room': room_obj,
                        'node': coap_node,
                        'floor': floor_str,
                        'room_num': room,
                        'assigned_port': unique_port
                    }
                    
                    logging.info(f"Created CoAP node: {room_id} on port {unique_port}")
                
                # Create metrics for node
                self.metrics[room_id] = NodeMetrics(
                    node_id=room_id,
                    node_type='mqtt' if room <= self.config['mqtt_rooms_per_floor'] else 'coap',
                    floor=floor_str,
                    room=room_id,
                    start_time=time.time()
                )
                
                node_counter += 1
        
        logging.info(f"Created {node_counter} total nodes")
        logging.info(f"MQTT nodes: {len([n for n in self.nodes.values() if n['type'] == 'mqtt'])}")
        logging.info(f"CoAP nodes: {len([n for n in self.nodes.values() if n['type'] == 'coap'])}")
    
    async def _start_all_nodes(self):
        """Start all nodes with proper error handling"""
        start_tasks = []
        
        for room_id, node_info in self.nodes.items():
            if node_info['type'] == 'mqtt':
                task = asyncio.create_task(self._start_mqtt_node(room_id, node_info))
            else:
                task = asyncio.create_task(self._start_coap_node(room_id, node_info))
            
            start_tasks.append(task)
        
        # Wait for all nodes to start (with timeout)
        try:
            await asyncio.wait_for(asyncio.gather(*start_tasks, return_exceptions=True), timeout=60)
        except asyncio.TimeoutError:
            logging.warning("Some nodes failed to start within timeout")
        
        # Count successful starts
        successful_starts = sum(1 for m in self.metrics.values() if m.status == "running")
        logging.info(f"Successfully started {successful_starts}/{len(self.nodes)} nodes")
    
    async def _start_mqtt_node(self, room_id: str, node_info: Dict):
        """Start individual MQTT node"""
        try:
            client = node_info['client']
            room = node_info['room']
            
            # Connect to broker
            connected = await client.connect(
                broker_host=self.config['mqtt_broker'],
                broker_port=self.config['mqtt_port'] if not self.config['use_tls'] else self.config['mqtt_tls_port']
            )
            
            if not connected:
                self.metrics[room_id].status = "failed"
                self.metrics[room_id].errors += 1
                return
            
            # Subscribe to commands
            await client.subscribe_to_commands(
                lambda cmd: self._handle_mqtt_command(room_id, cmd)
            )
            
            # Send initial status
            await client.publish_status({
                "status": "ONLINE",
                "node_type": "mqtt",
                "floor": node_info['floor']
            })
            
            self.metrics[room_id].status = "running"
            logging.info(f"MQTT node {room_id} started successfully")
            
        except Exception as e:
            self.metrics[room_id].status = "failed"
            self.metrics[room_id].errors += 1
            logging.error(f"Failed to start MQTT node {room_id}: {e}")
    
    async def _start_coap_node(self, room_id: str, node_info: Dict):
        """Start individual CoAP node"""
        try:
            node = node_info['node']
            
            # Start CoAP server
            await node.start()
            
            self.metrics[room_id].status = "running"
            logging.info(f"CoAP node {room_id} started successfully")
            
        except Exception as e:
            self.metrics[room_id].status = "failed"
            self.metrics[room_id].errors += 1
            logging.error(f"Failed to start CoAP node {room_id}: {e}")
    
    async def _handle_mqtt_command(self, room_id: str, command: Dict):
        """Handle incoming MQTT commands"""
        try:
            node_info = self.nodes.get(room_id)
            if not node_info:
                return
            
            room = node_info['room']
            
            # Process command
            if 'hvac_mode' in command:
                room.set_hvac_mode(command['hvac_mode'])
            
            if 'lighting_level' in command:
                room.set_lighting_level(command['lighting_level'])
            
            if 'emergency_lockout' in command:
                room.set_emergency_lockout(command['emergency_lockout'])
            
            self.metrics[room_id].messages_received += 1
            self.total_messages_received += 1
            self.metrics[room_id].last_activity = time.time()
            
            logging.info(f"Processed command for {room_id}: {command}")
            
        except Exception as e:
            self.metrics[room_id].errors += 1
            self.total_errors += 1
            logging.error(f"Error handling command for {room_id}: {e}")
    
    async def _simulation_loop(self):
        """Main simulation loop for telemetry generation"""
        while self.running:
            try:
                loop_start = time.time()
                
                # Generate telemetry from all nodes
                telemetry_tasks = []
                
                for room_id, node_info in self.nodes.items():
                    if node_info['type'] == 'mqtt' and self.metrics[room_id].status == "running":
                        task = asyncio.create_task(
                            self._send_mqtt_telemetry(room_id, node_info)
                        )
                        telemetry_tasks.append(task)
                
                # Wait for all telemetry to be sent
                if telemetry_tasks:
                    await asyncio.gather(*telemetry_tasks, return_exceptions=True)
                
                # Calculate sleep time to maintain tick interval
                loop_time = time.time() - loop_start
                sleep_time = max(0, self.config['tick_interval'] - loop_time)
                
                await asyncio.sleep(sleep_time)
                
            except Exception as e:
                logging.error(f"Error in simulation loop: {e}")
                await asyncio.sleep(1)
    
    async def _send_mqtt_telemetry(self, room_id: str, node_info: Dict):
        """Send telemetry from MQTT node"""
        try:
            client = node_info['client']
            room = node_info['room']
            
            # Update room physics
            room.update()
            
            # Get telemetry data
            telemetry = room.get_telemetry()
            
            # Send with QoS 1 for telemetry
            await client.publish_telemetry(telemetry, qos=1)
            
            self.metrics[room_id].messages_sent += 1
            self.total_messages_sent += 1
            self.metrics[room_id].last_activity = time.time()
            
        except Exception as e:
            self.metrics[room_id].errors += 1
            self.total_errors += 1
            logging.error(f"Error sending telemetry from {room_id}: {e}")
    
    async def _heartbeat_loop(self):
        """Send periodic heartbeats from all MQTT nodes"""
        while self.running:
            try:
                heartbeat_tasks = []
                
                for room_id, node_info in self.nodes.items():
                    if node_info['type'] == 'mqtt' and self.metrics[room_id].status == "running":
                        client = node_info['client']
                        task = asyncio.create_task(client.publish_heartbeat())
                        heartbeat_tasks.append(task)
                
                if heartbeat_tasks:
                    await asyncio.gather(*heartbeat_tasks, return_exceptions=True)
                
                await asyncio.sleep(self.config['heartbeat_interval'])
                
            except Exception as e:
                logging.error(f"Error in heartbeat loop: {e}")
                await asyncio.sleep(5)
    
    async def _performance_monitoring_loop(self):
        """Monitor and report performance metrics"""
        while self.running:
            try:
                await self._generate_performance_report()
                await asyncio.sleep(self.config['performance_report_interval'])
                
            except Exception as e:
                logging.error(f"Error in performance monitoring: {e}")
                await asyncio.sleep(30)
    
    async def _generate_performance_report(self):
        """Generate comprehensive performance report"""
        current_time = time.time()
        uptime = current_time - self.start_time if self.start_time else 0
        
        # Count nodes by status
        running_nodes = sum(1 for m in self.metrics.values() if m.status == "running")
        failed_nodes = sum(1 for m in self.metrics.values() if m.status == "failed")
        
        # Calculate rates
        messages_per_second = self.total_messages_sent / uptime if uptime > 0 else 0
        
        report = {
            "timestamp": int(current_time),
            "uptime_seconds": uptime,
            "total_nodes": len(self.nodes),
            "running_nodes": running_nodes,
            "failed_nodes": failed_nodes,
            "total_messages_sent": self.total_messages_sent,
            "total_messages_received": self.total_messages_received,
            "total_errors": self.total_errors,
            "messages_per_second": messages_per_second,
            "mqtt_nodes": len([n for n in self.nodes.values() if n['type'] == 'mqtt']),
            "coap_nodes": len([n for n in self.nodes.values() if n['type'] == 'coap'])
        }
        
        logging.info(f"Performance Report: {json.dumps(report, indent=2)}")
        
        # Save to file
        with open('performance_report.json', 'w') as f:
            json.dump(report, f, indent=2)
    
    async def _shutdown_gracefully(self):
        """Gracefully shutdown all nodes"""
        logging.info("Initiating graceful shutdown...")
        
        shutdown_tasks = []
        
        for room_id, node_info in self.nodes.items():
            if node_info['type'] == 'mqtt' and self.metrics[room_id].status == "running":
                task = asyncio.create_task(
                    self._shutdown_mqtt_node(room_id, node_info)
                )
                shutdown_tasks.append(task)
            elif node_info['type'] == 'coap' and self.metrics[room_id].status == "running":
                task = asyncio.create_task(
                    self._shutdown_coap_node(room_id, node_info)
                )
                shutdown_tasks.append(task)
        
        if shutdown_tasks:
            await asyncio.gather(*shutdown_tasks, return_exceptions=True)
        
        # Final performance report
        await self._generate_performance_report()
        
        logging.info("Phase 2 simulation shutdown complete")

    async def _shutdown_mqtt_node(self, room_id: str, node_info: Dict):
        """Shutdown individual MQTT node"""
        try:
            client = node_info['client']
            await client.disconnect()
            self.metrics[room_id].status = "stopped"
            logging.info(f"MQTT node {room_id} shutdown gracefully")
        except Exception as e:
            logging.error(f"Error shutting down MQTT node {room_id}: {e}")

    async def _shutdown_coap_node(self, room_id: str, node_info: Dict):
        """Shutdown individual CoAP node"""
        try:
            node = node_info['node']
            await node.stop()
            self.metrics[room_id].status = "stopped"
            logging.info(f"CoAP node {room_id} shutdown gracefully")
        except Exception as e:
            logging.error(f"Error shutting down CoAP node {room_id}: {e}")

async def main():
    """Main entry point"""
    # Create and start the world engine
    engine = Phase2WorldEngine()
    await engine.start_simulation()

if __name__ == "__main__":
    asyncio.run(main())
