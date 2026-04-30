#!/usr/bin/env python3
"""
Phase 2 Enhanced CoAP Server
Implements RFC 7641 Observable Resources, DTLS, and enterprise-grade features
"""
import asyncio
import json
import logging
import time
import random
import datetime
from typing import Dict, Set, Optional, Callable
from aiocoap import Message, Context, resource, ContentFormat
from aiocoap.numbers import Code
import ssl
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

class ObservableTelemetryResource(resource.Resource):
    """Observable telemetry resource implementing RFC 7641"""
    
    def __init__(self, room):
        super().__init__()
        self.room = room
        self.observers: Set[resource.ObservableResource] = set()
        self.last_telemetry = None
        self.last_update_time = 0
        self.update_interval = 5  # seconds
        self.notification_count = 0
        
    async def render_get(self, request):
        """Handle GET requests with observe support"""
        try:
            # Update room state
            self.room.update()
            telemetry = self.room.get_telemetry()
            
            # Add CoAP-specific metadata
            telemetry.update({
                "coap_node": self.room.room_id,
                "timestamp": int(time.time()),
                "message_type": "telemetry",
                "notification_count": self.notification_count
            })
            
            self.last_telemetry = telemetry
            self.last_update_time = time.time()
            
            payload = json.dumps(telemetry).encode('utf-8')
            
            # Create response with proper content format
            response = Message(
                payload=payload,
                content_format=ContentFormat.APPLICATION_JSON,
                code=Code.VALID
            )
            
            # Handle observe requests
            if request.opt.observe is not None:
                response.opt.observe = self.notification_count
                self.notification_count += 1
                logging.info(f"Added observer for {self.room.room_id} telemetry")
            
            return response
            
        except Exception as e:
            logging.error(f"Error rendering telemetry for {self.room.room_id}: {e}")
            return Message(
                payload=json.dumps({"error": str(e)}).encode('utf-8'),
                code=Code.INTERNAL_SERVER_ERROR
            )
    
    def add_observation(self, request, serverobservation):
        """Add observer for telemetry updates (RFC 7641)"""
        self.observers.add(serverobservation)
        serverobservation.accept()
        
        # Schedule periodic updates
        asyncio.create_task(self.periodic_updates(serverobservation))
        
        logging.info(f"Observer added for {self.room.room_id}: {len(self.observers)} total")
    
    async def periodic_updates(self, serverobservation):
        """Send periodic telemetry updates to observers"""
        while serverobservation in self.observers:
            try:
                await asyncio.sleep(self.update_interval)
                
                # Update room and check for changes
                old_telemetry = self.last_telemetry.copy() if self.last_telemetry else {}
                self.room.update()
                new_telemetry = self.room.get_telemetry()
                
                # Check if significant changes occurred
                if self._has_significant_change(old_telemetry, new_telemetry):
                    self.notification_count += 1
                    
                    # Prepare notification payload
                    notification_data = {
                        **new_telemetry,
                        "coap_node": self.room.room_id,
                        "timestamp": int(time.time()),
                        "message_type": "notification",
                        "notification_count": self.notification_count,
                        "change_detected": True
                    }
                    
                    payload = json.dumps(notification_data).encode('utf-8')
                    
                    # Send notification
                    notification = Message(
                        payload=payload,
                        content_format=ContentFormat.APPLICATION_JSON,
                        code=Code.VALID
                    )
                    notification.opt.observe = self.notification_count
                    
                    await serverobservation.trigger(notification)
                    logging.info(f"Notification sent for {self.room.room_id}: {self.notification_count}")
                    
            except Exception as e:
                logging.error(f"Error in periodic updates for {self.room.room_id}: {e}")
                break
    
    def _has_significant_change(self, old_data: Dict, new_data: Dict) -> bool:
        """Check if telemetry has significant changes"""
        if not old_data:
            return True
        
        # Check temperature change (>0.5°C)
        temp_change = abs(new_data.get('temperature', 0) - old_data.get('temperature', 0))
        if temp_change > 0.5:
            return True
        
        # Check occupancy change
        if new_data.get('occupancy') != old_data.get('occupancy'):
            return True
        
        # Check HVAC status change
        if new_data.get('hvac_active') != old_data.get('hvac_active'):
            return True
        
        # Check lighting change (>10%)
        light_change = abs(new_data.get('lighting_level', 0) - old_data.get('lighting_level', 0))
        if light_change > 10:
            return True
        
        return False
    
    def update_observers(self):
        """Manually trigger observer updates"""
        if self.observers:
            asyncio.create_task(self._notify_all_observers())
    
    async def _notify_all_observers(self):
        """Notify all observers of current state"""
        for observer in self.observers.copy():
            try:
                self.room.update()
                telemetry = self.room.get_telemetry()
                
                notification_data = {
                    **telemetry,
                    "coap_node": self.room.room_id,
                    "timestamp": int(time.time()),
                    "message_type": "manual_update",
                    "notification_count": self.notification_count
                }
                
                payload = json.dumps(notification_data).encode('utf-8')
                notification = Message(
                    payload=payload,
                    content_format=ContentFormat.APPLICATION_JSON,
                    code=Code.VALID
                )
                notification.opt.observe = self.notification_count + 1
                
                await observer.trigger(notification)
                
            except Exception as e:
                logging.error(f"Error notifying observer for {self.room.room_id}: {e}")
                self.observers.discard(observer)

class ActuatorResource(resource.Resource):
    """Resource for controlling room actuators"""
    
    def __init__(self, room):
        super().__init__()
        self.room = room
        self.command_history = []
    
    async def render_get(self, request):
        """Get current actuator status"""
        try:
            status = self.room.get_actuator_status()
            status.update({
                "coap_node": self.room.room_id,
                "timestamp": int(time.time()),
                "message_type": "actuator_status"
            })
            
            return Message(
                payload=json.dumps(status).encode('utf-8'),
                content_format=ContentFormat.APPLICATION_JSON,
                code=Code.VALID
            )
            
        except Exception as e:
            return Message(
                payload=json.dumps({"error": str(e)}).encode('utf-8'),
                code=Code.INTERNAL_SERVER_ERROR
            )
    
    async def render_put(self, request):
        """Handle actuator commands"""
        try:
            command_data = json.loads(request.payload.decode())
            
            # Log command
            self.command_history.append({
                "command": command_data,
                "timestamp": int(time.time()),
                "source": str(request.remote)
            })
            
            # Process commands
            response_data = {"coap_node": self.room.room_id, "timestamp": int(time.time())}
            
            if "hvac_mode" in command_data:
                self.room.set_hvac_mode(command_data["hvac_mode"])
                response_data["hvac_mode"] = command_data["hvac_mode"]
                response_data["hvac_status"] = "updated"
            
            if "lighting_level" in command_data:
                self.room.set_lighting_level(command_data["lighting_level"])
                response_data["lighting_level"] = command_data["lighting_level"]
                response_data["lighting_status"] = "updated"
            
            if "emergency_lockout" in command_data:
                self.room.set_emergency_lockout(command_data["emergency_lockout"])
                response_data["emergency_lockout"] = command_data["emergency_lockout"]
                response_data["lockout_status"] = "updated"
            
            logging.info(f"Actuator command processed for {self.room.room_id}: {command_data}")
            
            return Message(
                payload=json.dumps(response_data).encode('utf-8'),
                content_format=ContentFormat.APPLICATION_JSON,
                code=Code.CHANGED
            )
            
        except Exception as e:
            logging.error(f"Error processing actuator command for {self.room.room_id}: {e}")
            return Message(
                payload=json.dumps({"error": str(e)}).encode('utf-8'),
                code=Code.BAD_REQUEST
            )

class EnhancedCoAPServer:
    """Enterprise-grade CoAP server with DTLS and observability"""
    
    def __init__(self, room, port=5683, use_dtls=False):
        self.room = room
        self.port = port
        self.use_dtls = use_dtls
        self.context = None
        self.site = None
        self.running = False
        self.metrics = {
            'requests_handled': 0,
            'notifications_sent': 0,
            'start_time': None,
            'last_activity': None
        }
        
        # Create resources
        self.telemetry_resource = ObservableTelemetryResource(room)
        self.actuator_resource = ActuatorResource(room)
    
    async def start(self):
        """Start CoAP server with optional DTLS"""
        try:
            # Create CoAP context with DTLS if enabled
            if self.use_dtls:
                self.context = await self._create_dtls_context()
            else:
                self.context = await Context.create_server_context(self.port)
            
            # Create resource site
            self.site = resource.Site()
            
            # Add resources with proper paths
            self.site.add_resource(['telemetry'], self.telemetry_resource)
            self.site.add_resource(['actuators'], self.actuator_resource)
            self.site.add_resource(['status'], self._create_status_resource())
            
            # Mount site
            self.context.serversite = self.site
            
            self.running = True
            self.metrics['start_time'] = time.time()
            
            logging.info(f"CoAP Server for {self.room.room_id} started on port {self.port}")
            
            # Start periodic status updates
            asyncio.create_task(self._periodic_status_update())
            
        except Exception as e:
            logging.error(f"Failed to start CoAP Server for {self.room.room_id}: {e}")
            raise
    
    async def _create_dtls_context(self):
        """Create DTLS context for secure CoAP"""
        # Generate self-signed certificate (for development)
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        
        subject = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "CA"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "San Francisco"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "IoT Campus"),
            x509.NameAttribute(NameOID.COMMON_NAME, self.room.room_id),
        ])
        
        cert = x509.CertificateBuilder().subject_name(
            subject
        ).issuer_name(
            subject
        ).public_key(
            private_key.public_key()
        ).serial_number(
            x509.random_serial_number()
        ).not_valid_before(
            datetime.datetime.utcnow()
        ).not_valid_after(
            datetime.datetime.utcnow() + datetime.timedelta(days=365)
        ).add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName(f"{self.room.room_id}.local"),
                x509.IPAddress("127.0.0.1"),
            ]),
            critical=False,
        ).sign(private_key, hashes.SHA256())
        
        # Create SSL context for DTLS
        ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ssl_context.load_cert_chain(cert, private_key)
        
        # Create DTLS context
        return await Context.create_server_context(
            self.port, 
            bind="localhost", 
            ssl=ssl_context
        )
    
    def _create_status_resource(self):
        """Create server status resource"""
        class StatusResource(resource.Resource):
            def __init__(self, server):
                super().__init__()
                self.server = server
            
            async def render_get(self, request):
                status = {
                    "coap_node": self.server.room.room_id,
                    "server_status": "running" if self.server.running else "stopped",
                    "port": self.server.port,
                    "dtls_enabled": self.server.use_dtls,
                    "observers": len(self.server.telemetry_resource.observers),
                    "metrics": self.server.metrics,
                    "timestamp": int(time.time())
                }
                
                return Message(
                    payload=json.dumps(status).encode('utf-8'),
                    content_format=ContentFormat.APPLICATION_JSON,
                    code=Code.VALID
                )
        
        return StatusResource(self)
    
    async def _periodic_status_update(self):
        """Periodic status updates and health checks"""
        while self.running:
            try:
                await asyncio.sleep(30)  # Update every 30 seconds
                
                # Update metrics
                self.metrics['last_activity'] = time.time()
                
                # Trigger observer updates if needed
                self.telemetry_resource.update_observers()
                
            except Exception as e:
                logging.error(f"Error in periodic status update for {self.room.room_id}: {e}")
    
    async def stop(self):
        """Stop CoAP server gracefully"""
        self.running = False
        
        if self.context:
            await self.context.shutdown()
            logging.info(f"CoAP Server for {self.room.room_id} stopped")
    
    def get_metrics(self) -> Dict:
        """Get server performance metrics"""
        current_time = time.time()
        uptime = current_time - self.metrics['start_time'] if self.metrics['start_time'] else 0
        
        return {
            **self.metrics,
            'uptime_seconds': uptime,
            'requests_per_second': self.metrics['requests_handled'] / uptime if uptime > 0 else 0,
            'active_observers': len(self.telemetry_resource.observers)
        }

class EnhancedCoAPNode:
    """Complete CoAP node with enterprise features"""
    
    def __init__(self, room, port=5683, use_dtls=False):
        self.room = room
        self.server = EnhancedCoAPServer(room, port, use_dtls)
        self.running = False
    
    async def start(self):
        """Start CoAP node with startup jitter"""
        # Add startup jitter to prevent thundering herd
        await asyncio.sleep(random.uniform(0, 3))
        
        try:
            self.running = True
            await self.server.start()
            logging.info(f"CoAP Node {self.room.room_id} started successfully")
            
            # Keep node running
            while self.running:
                await asyncio.sleep(1)
                
        except Exception as e:
            logging.error(f"Failed to start CoAP Node {self.room.room_id}: {e}")
            raise
    
    async def stop(self):
        """Stop CoAP node"""
        self.running = False
        await self.server.stop()
    
    def get_metrics(self) -> Dict:
        """Get node metrics"""
        return self.server.get_metrics()

# Factory function to create CoAP nodes
def create_coap_node(room, port_offset=0, use_dtls=False) -> EnhancedCoAPNode:
    """Create an enhanced CoAP node for a room"""
    port = 5683 + port_offset
    return EnhancedCoAPNode(room, port, use_dtls)
