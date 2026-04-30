#!/usr/bin/env python3
"""
Simple MQTT Broker for testing IoT Campus simulation
Uses paho-mqtt's built-in broker functionality
"""
import asyncio
import logging
from paho.mqtt import broker as mqtt_broker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class SimpleMQTTBroker:
    def __init__(self, host='localhost', port=1883):
        self.host = host
        self.port = port
        self.broker = None
        
    async def start(self):
        """Start the MQTT broker"""
        try:
            # Create broker instance
            self.broker = mqtt_broker.Broker(self.host, self.port)
            
            logging.info(f"Starting MQTT Broker on {self.host}:{self.port}")
            
            # Start broker in a way that works with asyncio
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self.broker.start)
            
            logging.info("MQTT Broker started successfully")
            
            # Keep the broker running
            while True:
                await asyncio.sleep(1)
                
        except Exception as e:
            logging.error(f"Failed to start MQTT broker: {e}")
            raise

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
