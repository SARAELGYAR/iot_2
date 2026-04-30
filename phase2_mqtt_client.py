#!/usr/bin/env python3
"""
Phase 2 Enhanced MQTT Client
Implements QoS 2, TLS, LWT, and persistent connections for enterprise-grade IoT
"""
import asyncio
import json
import logging
import time
import ssl
import random
from typing import Dict, Optional, Callable
import gmqtt
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import datetime

class EnhancedMQTTClient:
    """Enterprise-grade MQTT client with QoS 2, TLS, and LWT support"""
    
    def __init__(self, client_id: str, room_id: str, floor_num: str, 
                 username: Optional[str] = None, password: Optional[str] = None,
                 use_tls: bool = True):
        self.client_id = client_id
        self.room_id = room_id
        self.floor_num = floor_num
        self.username = username
        self.password = password
        self.use_tls = use_tls
        
        # Create gmqtt client with enhanced configuration
        self.client = gmqtt.Client(client_id)
        
        # Set up callbacks
        self.client.on_message = self.on_message
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_subscribe = self.on_subscribe
        
        # Message tracking for QoS 2
        self.message_ids = set()
        self.received_messages = {}
        
        # Performance metrics
        self.metrics = {
            'messages_sent': 0,
            'messages_received': 0,
            'connection_time': None,
            'last_message_time': None,
            'qos2_deliveries': 0
        }
        
        # Configure LWT (Last Will and Testament)
        self._setup_lwt()
        
        # Configure TLS if enabled
        if self.use_tls:
            self._setup_tls()
    
    def _setup_lwt(self):
        """Configure Last Will and Testament with QoS 2 and retain"""
        lwt_topic = f"campus/b01/f{self.floor_num}/{self.room_id}/status"
        lwt_payload = {
            "status": "OFFLINE",
            "timestamp": int(time.time()),
            "client_id": self.client_id,
            "reason": "unexpected_disconnect",
            "floor": self.floor_num,
            "room": self.room_id
        }
        
        self.client.set_config({
            'will_message': {
                'topic': lwt_topic,
                'payload': json.dumps(lwt_payload),
                'qos': 2,  # QoS 2 for critical status messages
                'retain': True
            },
            'keepalive': 60,
            'clean_session': False,  # Persistent session
            'max_inflight_messages': 100,
            'max_queued_messages': 1000
        })
    
    def _setup_tls(self):
        """Configure TLS/SSL for secure MQTT connections"""
        context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        context.check_hostname = False  # For development
        context.verify_mode = ssl.CERT_NONE  # For development
        
        # In production, use proper certificates
        # context.load_cert_chain('client.crt', 'client.key')
        # context.load_verify_locations('ca.crt')
        
        self.client.set_config({
            'ssl': context,
            'tls_insecure': True  # Only for development
        })
    
    async def connect(self, broker_host: str = "localhost", broker_port: int = 1883):
        """Connect to MQTT broker with authentication and TLS"""
        try:
            logging.info(f"Connecting MQTT client {self.client_id} to {broker_host}:{broker_port}")
            
            # Connect with authentication if provided
            if self.username and self.password:
                await self.client.set_auth_credentials(self.username, self.password)
            
            # Use TLS port if enabled
            port = 8883 if self.use_tls else broker_port
            
            await self.client.connect(broker_host, port)
            self.metrics['connection_time'] = time.time()
            
            logging.info(f"MQTT Client {self.client_id} connected successfully")
            return True
            
        except Exception as e:
            logging.error(f"MQTT Connection failed for {self.client_id}: {e}")
            return False
    
    async def disconnect(self):
        """Graceful disconnect with LWT"""
        try:
            # Send offline status before disconnecting
            status_topic = f"campus/b01/f{self.floor_num}/{self.room_id}/status"
            status_payload = {
                "status": "OFFLINE",
                "timestamp": int(time.time()),
                "client_id": self.client_id,
                "reason": "graceful_shutdown"
            }
            
            await self.client.publish(status_topic, json.dumps(status_payload), qos=2, retain=True)
            
            # Disconnect
            await self.client.disconnect()
            logging.info(f"MQTT Client {self.client_id} disconnected gracefully")
            
        except Exception as e:
            logging.error(f"Error during disconnect for {self.client_id}: {e}")
    
    async def subscribe_to_commands(self, callback: Callable):
        """Subscribe to command topics with QoS 2"""
        try:
            cmd_topic = f"campus/b01/f{self.floor_num}/{self.room_id}/cmd"
            await self.client.subscribe(cmd_topic, qos=2)
            
            # Store callback for command processing
            self.command_callback = callback
            
            logging.info(f"Subscribed to commands: {cmd_topic}")
            
        except Exception as e:
            logging.error(f"Failed to subscribe to commands for {self.client_id}: {e}")
    
    async def publish_telemetry(self, telemetry_data: Dict, qos: int = 1):
        """Publish telemetry data with specified QoS"""
        try:
            telemetry_topic = f"campus/b01/f{self.floor_num}/{self.room_id}/telemetry"
            
            # Add metadata
            telemetry_data.update({
                "client_id": self.client_id,
                "floor": self.floor_num,
                "room": self.room_id,
                "timestamp": int(time.time()),
                "message_id": self._generate_message_id()
            })
            
            await self.client.publish(telemetry_topic, json.dumps(telemetry_data), qos=qos)
            self.metrics['messages_sent'] += 1
            self.metrics['last_message_time'] = time.time()
            
        except Exception as e:
            logging.error(f"Failed to publish telemetry for {self.client_id}: {e}")
    
    async def publish_status(self, status_data: Dict, qos: int = 2):
        """Publish status data with QoS 2 for critical messages"""
        try:
            status_topic = f"campus/b01/f{self.floor_num}/{self.room_id}/status"
            
            status_data.update({
                "client_id": self.client_id,
                "floor": self.floor_num,
                "room": self.room_id,
                "timestamp": int(time.time())
            })
            
            await self.client.publish(status_topic, json.dumps(status_data), qos=qos, retain=True)
            
        except Exception as e:
            logging.error(f"Failed to publish status for {self.client_id}: {e}")
    
    async def publish_heartbeat(self):
        """Publish periodic heartbeat"""
        try:
            heartbeat_topic = f"campus/b01/f{self.floor_num}/{self.room_id}/heartbeat"
            heartbeat_data = {
                "client_id": self.client_id,
                "floor": self.floor_num,
                "room": self.room_id,
                "timestamp": int(time.time()),
                "uptime": int(time.time() - self.metrics['connection_time']) if self.metrics['connection_time'] else 0,
                "messages_sent": self.metrics['messages_sent'],
                "messages_received": self.metrics['messages_received']
            }
            
            await self.client.publish(heartbeat_topic, json.dumps(heartbeat_data), qos=0)
            
        except Exception as e:
            logging.error(f"Failed to publish heartbeat for {self.client_id}: {e}")
    
    def _generate_message_id(self) -> int:
        """Generate unique message ID for tracking"""
        message_id = random.randint(1, 65535)
        while message_id in self.message_ids:
            message_id = random.randint(1, 65535)
        self.message_ids.add(message_id)
        return message_id
    
    # MQTT Callbacks
    def on_connect(self, client, flags, rc, properties):
        """Called when client connects to broker"""
        if rc == 0:
            logging.info(f"MQTT Client {self.client_id} connected successfully")
            # Send online status
            asyncio.create_task(self._send_online_status())
        else:
            logging.error(f"MQTT Client {self.client_id} failed to connect: {rc}")
    
    def on_disconnect(self, client, packet, exc=None):
        """Called when client disconnects"""
        logging.warning(f"MQTT Client {self.client_id} disconnected")
        if exc:
            logging.error(f"Disconnection exception: {exc}")
    
    def on_message(self, client, topic, payload, qos, properties):
        """Called when message is received"""
        try:
            message_data = json.loads(payload.decode())
            self.metrics['messages_received'] += 1
            
            logging.info(f"MQTT Client {self.client_id} received message on {topic}")
            
            # Handle command messages
            if "cmd" in topic:
                if hasattr(self, 'command_callback'):
                    asyncio.create_task(self.command_callback(message_data))
            
            # Track QoS 2 deliveries
            if qos == 2:
                self.metrics['qos2_deliveries'] += 1
                
        except Exception as e:
            logging.error(f"Error processing message for {self.client_id}: {e}")
    
    def on_subscribe(self, client, mid, qos, properties):
        """Called when subscription is confirmed"""
        logging.info(f"MQTT Client {self.client_id} subscribed with QoS {qos}")
    
    async def _send_online_status(self):
        """Send online status after connection"""
        status_data = {
            "status": "ONLINE",
            "timestamp": int(time.time()),
            "client_id": self.client_id,
            "floor": self.floor_num,
            "room": self.room_id
        }
        await self.publish_status(status_data)
    
    def get_metrics(self) -> Dict:
        """Get performance metrics"""
        current_time = time.time()
        uptime = current_time - self.metrics['connection_time'] if self.metrics['connection_time'] else 0
        
        return {
            **self.metrics,
            'uptime_seconds': uptime,
            'messages_per_second': self.metrics['messages_sent'] / uptime if uptime > 0 else 0
        }

# Factory function to create authenticated clients
def create_mqtt_client(room_id: str, floor_num: str, use_tls: bool = True) -> EnhancedMQTTClient:
    """Create an authenticated MQTT client for a room"""
    client_id = f"mqtt-{room_id}"
    
    # Generate credentials (in production, use proper credential management)
    username = f"floor_{floor_num}_{room_id}"
    password = f"secure_pass_{room_id}_{int(time.time()) % 10000}"
    
    return EnhancedMQTTClient(
        client_id=client_id,
        room_id=room_id,
        floor_num=floor_num,
        username=username,
        password=password,
        use_tls=use_tls
    )
