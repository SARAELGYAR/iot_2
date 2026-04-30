#!/usr/bin/env python3
"""
Generate Node-RED gateway flows for all 10 floors
"""
import json
import os
from pathlib import Path

def generate_floor_flows(floor_num: int) -> dict:
    """Generate Node-RED flows for a specific floor"""
    floor_str = f"{floor_num:02d}"
    
    # Base flow template for the floor
    flows = [
        {
            "id": f"phase2-floor-{floor_str}-tab",
            "type": "tab",
            "label": f"Phase 2 - Floor {floor_str} Gateway",
            "disabled": False,
            "info": f"Enterprise-grade Floor {floor_str} Gateway with MQTT↔CoAP translation, edge thinning, and QoS 2/CON support"
        },
        {
            "id": f"mqtt-broker-config-{floor_str}",
            "type": "mqtt-broker",
            "name": f"HiveMQ Enterprise Broker - Floor {floor_str}",
            "broker": "hivemq",
            "port": "1883",
            "tls": "",
            "clientid": f"gateway-floor-{floor_str}",
            "autoConnect": True,
            "credentials": {
                "username": f"gateway_floor_{floor_str}",
                "password": f"secure_pass_floor_{floor_str}"
            },
            "usetls": False,
            "protocol": "mqtt",
            "keepalive": "60",
            "cleansession": False,
            "birthTopic": f"campus/b01/f{floor_str}/gateway/status",
            "birthQos": "2",
            "birthPayload": '{"status":"ONLINE","gateway":"floor-' + floor_str + '","timestamp":${timestamp}}',
            "closeTopic": f"campus/b01/f{floor_str}/gateway/status",
            "closeQos": "2",
            "closePayload": '{"status":"OFFLINE","gateway":"floor-' + floor_str + '","reason":"graceful_shutdown","timestamp":${timestamp}}',
            "willTopic": f"campus/b01/f{floor_str}/gateway/status",
            "willQos": "2",
            "willPayload": '{"status":"OFFLINE","gateway":"floor-' + floor_str + '","reason":"unexpected_disconnect","timestamp":${timestamp}}',
            "sessionExpiry": ""
        }
    ]
    
    # MQTT telemetry subscription
    flows.append({
        "id": f"mqtt-telemetry-sub-{floor_str}",
        "type": "mqtt in",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"MQTT Telemetry - Floor {floor_str}",
        "topic": f"campus/b01/f{floor_str}/r00[1-9]/telemetry",
        "qos": "1",
        "datatype": "json",
        "broker": f"mqtt-broker-config-{floor_str}",
        "nl": False,
        "rap": False,
        "inputs": 0,
        "x": 150,
        "y": 100,
        "wires": [["mqtt-telemetry-parser-" + floor_str, "edge-aggregator-" + floor_str]]
    })
    
    # MQTT command subscription
    flows.append({
        "id": f"mqtt-commands-sub-{floor_str}",
        "type": "mqtt in",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"MQTT Commands (QoS 2) - Floor {floor_str}",
        "topic": f"campus/b01/f{floor_str}/r00[1-9]/cmd",
        "qos": "2",
        "datatype": "json",
        "broker": f"mqtt-broker-config-{floor_str}",
        "nl": False,
        "rap": False,
        "inputs": 0,
        "x": 150,
        "y": 200,
        "wires": [["command-router-" + floor_str]]
    })
    
    # Add telemetry parser node
    flows.append({
        "id": f"mqtt-telemetry-parser-{floor_str}",
        "type": "function",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"Parse MQTT Telemetry - Floor {floor_str}",
        "func": f"// Parse MQTT telemetry for Floor {floor_str}\\nconst telemetry = msg.payload;\\nconst topic_parts = msg.topic.split('/');\\n\\nmsg.enriched = {{\\n  protocol: 'MQTT',\\n  gateway: 'floor-{floor_str}',\\n  floor: '{floor_str}',\\n  room_id: topic_parts[3],\\n  timestamp: telemetry.timestamp || Date.now(),\\n  temperature: telemetry.temperature,\\n  humidity: telemetry.humidity || 0,\\n  occupancy: telemetry.occupancy || false,\\n  hvac_mode: telemetry.hvac_mode || 'OFF',\\n  lighting_level: telemetry.lighting_level || 0\\n}};\\n\\nreturn msg;",
        "outputs": 1,
        "noerr": 0,
        "initialize": "",
        "finalize": "",
        "libs": [],
        "x": 400,
        "y": 100,
        "wires": [["thingsboard-publisher-" + floor_str]]
    })
    
    # Add ThingsBoard publisher
    flows.append({
        "id": f"thingsboard-publisher-{floor_str}",
        "type": "http request",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"Publish to ThingsBoard - Floor {floor_str}",
        "method": "POST",
        "ret": "obj",
        "paytoqs": "ignore",
        "url": "http://thingsboard:9090/api/v1/telemetry",
        "tls": "",
        "persist": False,
        "proxy": "",
        "authType": "",
        "senderr": False,
        "x": 650,
        "y": 100,
        "wires": [["debug-thingsboard-" + floor_str]]
    })
    
    # Add debug node
    flows.append({
        "id": f"debug-thingsboard-{floor_str}",
        "type": "debug",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"Debug ThingsBoard - Floor {floor_str}",
        "active": True,
        "tosidebar": True,
        "console": False,
        "tostatus": False,
        "complete": "payload",
        "targetType": "msg",
        "statusVal": "",
        "statusType": "auto",
        "x": 900,
        "y": 100,
        "wires": []
    })
    
    # Add command router
    flows.append({
        "id": f"command-router-{floor_str}",
        "type": "switch",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"Route Commands - Floor {floor_str}",
        "property": "payload",
        "propertyType": "msg",
        "rules": [
            {
                "t": "hask",
                "v": "hvac",
                "vt": "msg"
            },
            {
                "t": "hask",
                "v": "lighting_dimmer",
                "vt": "msg"
            },
            {
                "t": "else"
            }
        ],
        "checkall": "true",
        "repair": False,
        "outputs": 3,
        "x": 400,
        "y": 200,
        "wires": [
            ["hvac-handler-" + floor_str],
            ["lighting-handler-" + floor_str],
            ["generic-handler-" + floor_str]
        ]
    })
    
    # Add HVAC handler
    flows.append({
        "id": f"hvac-handler-{floor_str}",
        "type": "function",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"HVAC Command Handler - Floor {floor_str}",
        "func": f"// Process HVAC commands for Floor {floor_str}\\nconst room_id = msg.topic.split('/')[3];\\nmsg.command = {{\\n  hvac_mode: msg.payload.hvac.toUpperCase(),\\n  timestamp: Date.now()\\n}};\\nmsg.target_room = room_id;\\nreturn msg;",
        "outputs": 1,
        "noerr": 0,
        "initialize": "",
        "finalize": "",
        "libs": [],
        "x": 650,
        "y": 150,
        "wires": [["coap-translator-" + floor_str]]
    })
    
    # Add edge aggregator
    flows.append({
        "id": f"edge-aggregator-{floor_str}",
        "type": "function",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"Edge Intelligence - Floor {floor_str}",
        "func": f"// Edge intelligence for Floor {floor_str}\\nconst context = this || {{}};\\nif (!context.floorData) {{\\n  context.floorData = {{\\n    temperatures: [],\\n    humidity: [],\\n    occupancy: [],\\n    lastReset: Date.now()\\n  }};\\n}}\\n\\nconst now = Date.now();\\nconst data = context.floorData;\\n\\ndata.temperatures.push(msg.payload.temperature);\\ndata.humidity.push(msg.payload.humidity || 0);\\ndata.occupancy.push(msg.payload.occupancy ? 1 : 0);\\n\\nif (now - data.lastReset >= 60000) {{\\n  const avgTemp = data.temperatures.reduce((a, b) => a + b, 0) / data.temperatures.length;\\n  const avgHumidity = data.humidity.reduce((a, b) => a + b, 0) / data.humidity.length;\\n  const avgOccupancy = data.occupancy.reduce((a, b) => a + b, 0) / data.occupancy.length;\\n  \\n  msg.aggregated = {{\\n    floor: '{floor_str}',\\n    timestamp: now,\\n    avg_temperature: Math.round(avgTemp * 10) / 10,\\n    avg_humidity: Math.round(avgHumidity * 10) / 10,\\n    avg_occupancy: Math.round(avgOccupancy * 100),\\n    sample_count: data.temperatures.length\\n  }};\\n  \\n  data.temperatures = [];\\n  data.humidity = [];\\n  data.occupancy = [];\\n  data.lastReset = now;\\n  \\n  return msg;\\n}}\\n\\nreturn null;",
        "outputs": 1,
        "noerr": 0,
        "initialize": "",
        "finalize": "",
        "libs": [],
        "x": 400,
        "y": 450,
        "wires": [["aggregated-debug-" + floor_str]]
    })
    
    # Add aggregated debug
    flows.append({
        "id": f"aggregated-debug-{floor_str}",
        "type": "debug",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"Debug Aggregated - Floor {floor_str}",
        "active": True,
        "tosidebar": True,
        "console": False,
        "tostatus": False,
        "complete": "aggregated",
        "targetType": "msg",
        "statusVal": "",
        "statusType": "auto",
        "x": 650,
        "y": 450,
        "wires": []
    })
    
    # Add CoAP translator
    flows.append({
        "id": f"coap-translator-{floor_str}",
        "type": "coap request",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"MQTT to CoAP PUT - Floor {floor_str}",
        "method": "PUT",
        "url": "coap://localhost:5683/actuators",
        "payload": "msg.command",
        "contentType": "application/json",
        "confirmable": True,
        "observe": False,
        "block1": False,
        "block2": False,
        "size1": 1024,
        "size2": 1024,
        "x": 900,
        "y": 150,
        "wires": [["debug-coap-" + floor_str]]
    })
    
    # Add CoAP debug
    flows.append({
        "id": f"debug-coap-{floor_str}",
        "type": "debug",
        "z": f"phase2-floor-{floor_str}-tab",
        "name": f"Debug CoAP - Floor {floor_str}",
        "active": True,
        "tosidebar": True,
        "console": False,
        "tostatus": False,
        "complete": "payload",
        "targetType": "msg",
        "statusVal": "",
        "statusType": "auto",
        "x": 1150,
        "y": 150,
        "wires": []
    })
    
    return flows

def generate_all_gateway_flows():
    """Generate flows for all 10 floors"""
    all_flows = []
    
    for floor in range(1, 11):
        floor_flows = generate_floor_flows(floor)
        all_flows.extend(floor_flows)
    
    return all_flows

def save_gateway_flows():
    """Save gateway flows to files"""
    flows_dir = Path("node-red-flows")
    flows_dir.mkdir(exist_ok=True)
    
    # Generate individual floor flows
    for floor in range(1, 11):
        floor_str = f"{floor:02d}"
        floor_flows = generate_floor_flows(floor)
        
        floor_dir = flows_dir / f"floor-{floor_str}"
        floor_dir.mkdir(exist_ok=True)
        
        flows_file = floor_dir / "flows.json"
        with open(flows_file, 'w') as f:
            json.dump(floor_flows, f, indent=2)
        
        print(f"Generated flows for Floor {floor_str}: {flows_file}")
    
    # Generate combined flows file
    all_flows = generate_all_gateway_flows()
    combined_file = flows_dir / "phase2_all_floors.json"
    with open(combined_file, 'w') as f:
        json.dump(all_flows, f, indent=2)
    
    print(f"Generated combined flows: {combined_file}")

if __name__ == "__main__":
    save_gateway_flows()
