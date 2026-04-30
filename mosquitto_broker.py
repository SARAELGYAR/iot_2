#!/usr/bin/env python3
"""
Simple MQTT Broker using socket programming
Basic implementation for testing IoT Campus simulation
"""
import asyncio
import socket
import logging
import json
from typing import Dict, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class MQTTMessage:
    def __init__(self, topic: str, payload: bytes, qos: int = 0, retain: bool = False):
        self.topic = topic
        self.payload = payload
        self.qos = qos
        self.retain = retain

class MQTTClient:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, client_id: str):
        self.reader = reader
        self.writer = writer
        self.client_id = client_id
        self.subscriptions: Dict[str, int] = {}
        self.connected = True

class SimpleMQTTBroker:
    def __init__(self, host='localhost', port=1883):
        self.host = host
        self.port = port
        self.clients: Dict[str, MQTTClient] = {}
        self.subscriptions: Dict[str, Set[str]] = {}  # topic -> set of client_ids
        self.retained_messages: Dict[str, MQTTMessage] = {}
        
    async def start(self):
        """Start the MQTT broker"""
        try:
            server = await asyncio.start_server(
                self.handle_client, 
                self.host, 
                self.port
            )
            
            logging.info(f"MQTT Broker started on {self.host}:{self.port}")
            
            async with server:
                await server.serve_forever()
                
        except Exception as e:
            logging.error(f"Failed to start MQTT broker: {e}")
            raise
    
    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle incoming client connections"""
        try:
            # Simple MQTT protocol simulation
            # In a real implementation, we'd parse MQTT packets
            
            # Read client identification
            data = await reader.read(1024)
            if not data:
                return
                
            # Simple handshake - assume client sends client_id
            client_id = data.decode().strip()
            
            # Create client
            client = MQTTClient(reader, writer, client_id)
            self.clients[client_id] = client
            
            logging.info(f"Client connected: {client_id}")
            
            # Send connection acknowledgment
            writer.write(b"CONNECTED\n")
            await writer.drain()
            
            # Handle client messages
            while client.connected:
                try:
                    data = await asyncio.wait_for(reader.read(1024), timeout=60)
                    if not data:
                        break
                        
                    # Parse simple message format: "topic:payload"
                    message = data.decode().strip()
                    if ":" in message:
                        topic, payload = message.split(":", 1)
                        await self.publish_message(topic, payload.encode(), client_id)
                        
                except asyncio.TimeoutError:
                    break
                except Exception as e:
                    logging.error(f"Error handling client {client_id}: {e}")
                    break
            
        except Exception as e:
            logging.error(f"Client connection error: {e}")
        finally:
            await self.disconnect_client(client_id)
    
    async def publish_message(self, topic: str, payload: bytes, sender_id: str):
        """Publish message to subscribed clients"""
        message = MQTTMessage(topic, payload)
        
        # Store retained message
        if message.retain:
            self.retained_messages[topic] = message
        
        # Send to subscribed clients
        matching_clients = set()
        for subscribed_topic, clients in self.subscriptions.items():
            if self.topic_matches(topic, subscribed_topic):
                matching_clients.update(clients)
        
        # Remove sender from recipients
        matching_clients.discard(sender_id)
        
        # Send to all matching clients
        for client_id in matching_clients:
            if client_id in self.clients:
                client = self.clients[client_id]
                try:
                    response = f"{topic}:{payload.decode()}\n"
                    client.writer.write(response.encode())
                    await client.writer.drain()
                except Exception as e:
                    logging.error(f"Failed to send to client {client_id}: {e}")
        
        logging.info(f"Published to topic {topic}: {len(matching_clients)} clients")
    
    def topic_matches(self, topic: str, subscription: str) -> bool:
        """Simple topic matching (supports wildcards)"""
        if subscription == "#":
            return True
        
        if "+" in subscription or "#" in subscription:
            # Simple wildcard support
            sub_parts = subscription.split("/")
            topic_parts = topic.split("/")
            
            for i, sub_part in enumerate(sub_parts):
                if i >= len(topic_parts):
                    return False
                if sub_part == "#":
                    return True
                if sub_part != "+" and sub_part != topic_parts[i]:
                    return False
            return len(sub_parts) == len(topic_parts)
        
        return topic == subscription
    
    async def disconnect_client(self, client_id: str):
        """Disconnect client and cleanup"""
        if client_id in self.clients:
            client = self.clients[client_id]
            
            # Remove client from subscriptions
            for topic, clients in self.subscriptions.items():
                clients.discard(client_id)
            
            # Close connection
            try:
                client.writer.close()
                await client.writer.wait_closed()
            except:
                pass
            
            # Remove client
            del self.clients[client_id]
            logging.info(f"Client disconnected: {client_id}")

async def main():
    """Main function to run the broker"""
    broker = SimpleMQTTBroker()
    
    try:
        await broker.start()
    except KeyboardInterrupt:
        logging.info("MQTT Broker stopped by user")
    except Exception as e:
        logging.error(f"MQTT Broker error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
