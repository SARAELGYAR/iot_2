#!/usr/bin/env python3
"""
Phase 2 ThingsBoard Setup
Configures device registry, asset hierarchy, and rule chains for 200 IoT devices
"""
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Dict, List

class ThingsBoardPhase2Setup:
    """ThingsBoard configuration for Phase 2 IoT Campus"""
    
    def __init__(self, output_dir: str = "thingsboard"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Device profiles for different node types
        self.device_profiles = {
            "mqtt_thermal_sensor": {
                "name": "MQTT Thermal Sensor",
                "type": "DEFAULT",
                "transport_type": "MQTT",
                "description": "MQTT-based thermal sensor with temperature, humidity, and occupancy",
                "profile_data": {
                    "configuration": {
                        "type": "DEFAULT"
                    },
                    "transportConfiguration": {
                        "type": "MQTT",
                        "mqtt": {
                            "deviceTelemetryTopic": "campus/b01/f01/r001/telemetry",
                            "deviceAttributesTopic": "campus/b01/f01/r001/attributes"
                        }
                    }
                },
                "provision_device_key": f"mqtt_provision_{uuid.uuid4().hex[:8]}"
            },
            "coap_thermal_sensor": {
                "name": "CoAP Thermal Sensor",
                "type": "DEFAULT",
                "transport_type": "COAP",
                "description": "CoAP-based thermal sensor with observable telemetry",
                "profile_data": {
                    "configuration": {
                        "type": "DEFAULT"
                    },
                    "transportConfiguration": {
                        "type": "COAP",
                        "coap": {
                            "deviceTelemetryResource": "/telemetry",
                            "deviceAttributesResource": "/attributes"
                        }
                    }
                },
                "provision_device_key": f"coap_provision_{uuid.uuid4().hex[:8]}"
            }
        }
        
        # Device types for categorization
        self.device_types = {
            "mqtt_sensor": {
                "name": "MQTT Thermal Sensor",
                "description": "MQTT protocol thermal sensor"
            },
            "coap_sensor": {
                "name": "CoAP Thermal Sensor", 
                "description": "CoAP protocol thermal sensor with observability"
            }
        }
    
    def generate_device_registry(self):
        """Generate device registry for all 200 devices"""
        devices = []
        
        for floor in range(1, 11):
            floor_str = f"{floor:02d}"
            
            for room in range(1, 21):
                room_id = f"b01-f{floor_str}-r{room:03d}"
                room_num = room
                
                # Determine device type (MQTT for rooms 1-10, CoAP for rooms 11-20)
                is_mqtt = room_num <= 10
                
                device = {
                    "id": str(uuid.uuid4()),
                    "name": f"Room {room_id}",
                    "type": "mqtt_thermal_sensor" if is_mqtt else "coap_thermal_sensor",
                    "label": f"Floor {floor_str} Room {room:03d}",
                    "device_profile_id": {
                        "entityType": "DEVICE_PROFILE",
                        "id": str(uuid.uuid4())
                    },
                    "device_data": {
                        "configuration": {
                            "type": "DEFAULT"
                        },
                        "transportConfiguration": {
                            "type": "MQTT" if is_mqtt else "COAP"
                        }
                    },
                    "firmware_id": None,
                    "software_id": None,
                    "additional_info": {
                        "room_id": room_id,
                        "floor": floor_str,
                        "room_number": room_num,
                        "protocol": "MQTT" if is_mqtt else "CoAP",
                        "building": "b01",
                        "gateway": f"floor-{floor_str}",
                        "mqtt_topic": f"campus/b01/f{floor_str}/{room_id}/telemetry" if is_mqtt else None,
                        "coap_port": 5683 + (room_num - 11) if not is_mqtt else None,
                        "created_timestamp": int(datetime.now().timestamp() * 1000)
                    },
                    "customer_id": {
                        "entityType": "CUSTOMER",
                        "id": str(uuid.uuid4())
                    }
                }
                
                # Add device credentials
                device["credentials"] = {
                    "id": str(uuid.uuid4()),
                    "credentials_type": "X509_CERTIFICATE" if is_mqtt else "ACCESS_TOKEN",
                    "credentials_id": room_id,
                    "credentials_value": f"{room_id}_token_{uuid.uuid4().hex[:16]}" if not is_mqtt else None,
                    "credentials_type_id": str(uuid.uuid4())
                }
                
                devices.append(device)
        
        return devices
    
    def generate_asset_hierarchy(self):
        """Generate Campus → Building → Floor → Room asset hierarchy"""
        assets = []
        
        # Campus asset
        campus_asset = {
            "id": str(uuid.uuid4()),
            "name": "IoT Campus",
            "type": "campus",
            "label": "IoT Campus Building B01",
            "additional_info": {
                "location": "San Francisco, CA",
                "total_floors": 10,
                "total_rooms": 200,
                "building_code": "b01",
                "created_timestamp": int(datetime.now().timestamp() * 1000)
            }
        }
        assets.append(campus_asset)
        
        campus_id = campus_asset["id"]
        
        # Building asset (already have campus, but let's add building for completeness)
        building_asset = {
            "id": str(uuid.uuid4()),
            "name": "Building B01",
            "type": "building",
            "label": "Building B01",
            "additional_info": {
                "building_code": "b01",
                "total_floors": 10,
                "total_rooms": 200,
                "parent_id": campus_id,
                "created_timestamp": int(datetime.now().timestamp() * 1000)
            }
        }
        assets.append(building_asset)
        
        building_id = building_asset["id"]
        
        # Floor assets
        floor_assets = []
        for floor in range(1, 11):
            floor_str = f"{floor:02d}"
            
            floor_asset = {
                "id": str(uuid.uuid4()),
                "name": f"Floor {floor_str}",
                "type": "floor",
                "label": f"Floor {floor_str}",
                "additional_info": {
                    "floor_number": floor_str,
                    "total_rooms": 20,
                    "mqtt_rooms": 10,
                    "coap_rooms": 10,
                    "parent_id": building_id,
                    "gateway": f"floor-{floor_str}",
                    "created_timestamp": int(datetime.now().timestamp() * 1000)
                }
            }
            assets.append(floor_asset)
            floor_assets.append(floor_asset)
        
        # Room assets
        for floor in range(1, 11):
            floor_str = f"{floor:02d}"
            floor_asset = next(f for f in floor_assets if f["additional_info"]["floor_number"] == floor_str)
            floor_id = floor_asset["id"]
            
            for room in range(1, 21):
                room_id = f"b01-f{floor_str}-r{room:03d}"
                room_num = room
                is_mqtt = room_num <= 10
                
                room_asset = {
                    "id": str(uuid.uuid4()),
                    "name": f"Room {room_id}",
                    "type": "room",
                    "label": f"Room {room_id}",
                    "additional_info": {
                        "room_id": room_id,
                        "room_number": room_num,
                        "floor": floor_str,
                        "protocol": "MQTT" if is_mqtt else "CoAP",
                        "parent_id": floor_id,
                        "building": "b01",
                        "gateway": f"floor-{floor_str}",
                        "created_timestamp": int(datetime.now().timestamp() * 1000)
                    }
                }
                assets.append(room_asset)
        
        return assets
    
    def generate_entity_relations(self, devices: List[Dict], assets: List[Dict]):
        """Generate relations between devices and assets"""
        relations = []
        
        # Find assets by type
        campus_asset = next((a for a in assets if a["type"] == "campus"), None)
        building_asset = next((a for a in assets if a["type"] == "building"), None)
        floor_assets = {f["additional_info"]["floor_number"]: f for f in assets if f["type"] == "floor"}
        room_assets = {f["additional_info"]["room_id"]: f for f in assets if f["type"] == "room"}
        
        # Create relations for each device
        for device in devices:
            room_id = device["additional_info"]["room_id"]
            floor = device["additional_info"]["floor"]
            protocol = device["additional_info"]["protocol"]
            
            # Device to Room relation
            if room_id in room_assets:
                relations.append({
                    "id": str(uuid.uuid4()),
                    "type": "Contains",
                    "type_group": "COMMON",
                    "to": {
                        "entityType": "DEVICE",
                        "id": device["id"]
                    },
                    "from": {
                        "entityType": "ASSET",
                        "id": room_assets[room_id]["id"]
                    },
                    "additional_info": {
                        "relation_type": "device_to_room",
                        "protocol": protocol,
                        "created_timestamp": int(datetime.now().timestamp() * 1000)
                    }
                })
            
            # Room to Floor relation
            if room_id in room_assets and floor in floor_assets:
                relations.append({
                    "id": str(uuid.uuid4()),
                    "type": "Contains",
                    "type_group": "COMMON",
                    "to": {
                        "entityType": "ASSET",
                        "id": room_assets[room_id]["id"]
                    },
                    "from": {
                        "entityType": "ASSET",
                        "id": floor_assets[floor]["id"]
                    },
                    "additional_info": {
                        "relation_type": "room_to_floor",
                        "created_timestamp": int(datetime.now().timestamp() * 1000)
                    }
                })
        
        # Floor to Building relations
        for floor_asset in floor_assets.values():
            relations.append({
                "id": str(uuid.uuid4()),
                "type": "Contains",
                "type_group": "COMMON",
                "to": {
                    "entityType": "ASSET",
                    "id": floor_asset["id"]
                },
                "from": {
                    "entityType": "ASSET",
                    "id": building_asset["id"]
                },
                "additional_info": {
                    "relation_type": "floor_to_building",
                    "created_timestamp": int(datetime.now().timestamp() * 1000)
                }
            })
        
        # Building to Campus relation
        relations.append({
            "id": str(uuid.uuid4()),
            "type": "Contains",
            "type_group": "COMMON",
            "to": {
                "entityType": "ASSET",
                "id": building_asset["id"]
            },
            "from": {
                "entityType": "ASSET",
                "id": campus_asset["id"]
            },
            "additional_info": {
                "relation_type": "building_to_campus",
                "created_timestamp": int(datetime.now().timestamp() * 1000)
            }
        })
        
        return relations
    
    def generate_rule_chains(self):
        """Generate ThingsBoard rule chains for telemetry processing"""
        rule_chains = []
        
        # Main telemetry processing rule chain
        main_rule_chain = {
            "id": str(uuid.uuid4()),
            "name": "IoT Campus Telemetry Processing",
            "type": "CORE",
            "debug_mode": False,
            "configuration": {
                "type": "CORE"
            },
            "additional_info": {
                "description": "Main rule chain for processing IoT campus telemetry",
                "version": "1.0",
                "created_timestamp": int(datetime.now().timestamp() * 1000)
            },
            "rule_chain_nodes": [
                # Message type switch
                {
                    "id": str(uuid.uuid4()),
                    "type": "org.thingsboard.rule.engine.filter.TbMsgTypeSwitchNode",
                    "name": "Message Type Filter",
                    "debug_mode": False,
                    "configuration": {
                        "version": 0,
                        "messageTypes": ["POST_TELEMETRY_REQUEST", "POST_ATTRIBUTES_REQUEST", "ATTRIBUTES_UPDATED_NOTIFICATION"]
                    },
                    "additional_info": {
                        "description": "Filter messages by type"
                    }
                },
                # Telemetry processing
                {
                    "id": str(uuid.uuid4()),
                    "type": "org.thingsboard.rule.engine.transform.TbTransformNode",
                    "name": "Process Telemetry",
                    "debug_mode": False,
                    "configuration": {
                        "version": 0,
                        "jsScript": """
                        // Process incoming telemetry
                        var telemetry = msg;
                        var metadata = metadata;
                        
                        // Add processing timestamp
                        telemetry.processed_timestamp = Date.now();
                        
                        // Add protocol detection
                        if (metadata.deviceType === 'mqtt_thermal_sensor') {
                            telemetry.protocol = 'MQTT';
                        } else if (metadata.deviceType === 'coap_thermal_sensor') {
                            telemetry.protocol = 'CoAP';
                        }
                        
                        // Temperature alerts
                        if (telemetry.temperature > 30) {
                            telemetry.temperature_alert = 'HIGH';
                        } else if (telemetry.temperature < 15) {
                            telemetry.temperature_alert = 'LOW';
                        } else {
                            telemetry.temperature_alert = 'NORMAL';
                        }
                        
                        // Occupancy-based efficiency
                        if (telemetry.occupancy === false && telemetry.lighting_level > 30) {
                            telemetry.efficiency_alert = 'LIGHTS_WASTE';
                        }
                        
                        return {msg: telemetry, metadata: metadata, msgType: msgType};
                        """
                    },
                    "additional_info": {
                        "description": "Process and enrich telemetry data"
                    }
                },
                # Alert generator
                {
                    "id": str(uuid.uuid4()),
                    "type": "org.thingsboard.rule.engine.filter.TbMsgFilterNode",
                    "name": "Alert Filter",
                    "debug_mode": False,
                    "configuration": {
                        "version": 0,
                        "filter": {
                            "type": "COMPLEX",
                            "config": {
                                "query": "temperature_alert != 'NORMAL' OR efficiency_alert == 'LIGHTS_WASTE'"
                            }
                        }
                    },
                    "additional_info": {
                        "description": "Filter for alert conditions"
                    }
                },
                # Create alert
                {
                    "id": str(uuid.uuid4()),
                    "type": "org.thingsboard.rule.engine.action.TbCreateAlarmNode",
                    "name": "Create Alert",
                    "debug_mode": False,
                    "configuration": {
                        "version": 0,
                        "alarmType": "ROOM_ALERT",
                        "createRules": {
                            "type": "COMPLEX",
                            "config": {
                                "query": "temperature_alert != 'NORMAL' OR efficiency_alert == 'LIGHTS_WASTE'"
                            }
                        },
                        "severity": "CRITICAL",
                        "propagate": True,
                        "clearRule": {
                            "type": "COMPLEX",
                            "config": {
                                "query": "temperature_alert == 'NORMAL' AND efficiency_alert != 'LIGHTS_WASTE'"
                            }
                        }
                    },
                    "additional_info": {
                        "description": "Create alerts for abnormal conditions"
                    }
                },
                # Save telemetry
                {
                    "id": str(uuid.uuid4()),
                    "type": "org.thingsboard.rule.engine.action.TbSaveTimeseriesNode",
                    "name": "Save Telemetry",
                    "debug_mode": False,
                    "configuration": {
                        "version": 0
                    },
                    "additional_info": {
                        "description": "Save processed telemetry to database"
                    }
                }
            ],
            "rule_chain_connections": [
                # Connect message type filter to telemetry processing
                {
                    "id": str(uuid.uuid4()),
                    "type": "SUCCESS",
                    "from_index": 0,
                    "to_index": 1,
                    "additional_info": {}
                },
                # Connect telemetry processing to alert filter
                {
                    "id": str(uuid.uuid4()),
                    "type": "SUCCESS",
                    "from_index": 1,
                    "to_index": 2,
                    "additional_info": {}
                },
                # Connect alert filter to create alert
                {
                    "id": str(uuid.uuid4()),
                    "type": "TRUE",
                    "from_index": 2,
                    "to_index": 3,
                    "additional_info": {}
                },
                # Connect alert filter to save telemetry (FALSE path)
                {
                    "id": str(uuid.uuid4()),
                    "type": "FALSE",
                    "from_index": 2,
                    "to_index": 4,
                    "additional_info": {}
                },
                # Connect create alert to save telemetry
                {
                    "id": str(uuid.uuid4()),
                    "type": "SUCCESS",
                    "from_index": 3,
                    "to_index": 4,
                    "additional_info": {}
                }
            ]
        }
        
        rule_chains.append(main_rule_chain)
        
        return rule_chains
    
    def generate_dashboards(self):
        """Generate ThingsBoard dashboard configurations"""
        dashboards = []
        
        # Main campus dashboard
        campus_dashboard = {
            "id": str(uuid.uuid4()),
            "title": "IoT Campus Overview",
            "description": "Real-time overview of the entire IoT campus",
            "image": None,
            "mobile_hide": False,
            "mobile_order": 0,
            "configuration": {
                "widgets": [
                    {
                        "id": str(uuid.uuid4()),
                        "type": "timeseries",
                        "title": "Campus Temperature Overview",
                        "config": {
                            "datasources": [
                                {
                                    "type": "entity",
                                    "entityType": "DEVICE",
                                    "dataKeys": [
                                        {
                                            "name": "temperature",
                                            "type": "timeseries",
                                            "label": "Temperature (°C)",
                                            "color": "#4caf50"
                                        }
                                    ]
                                }
                            ],
                            "timewindow": {
                                "realtime": {
                                    "timewindowMs": 60000
                                }
                            },
                            "settings": {
                                "showTooltip": True,
                                "showLegend": True,
                                "useAdvancedFunc": False
                            }
                        },
                        "sizeX": 8,
                        "sizeY": 6,
                        "row": 0,
                        "col": 0
                    },
                    {
                        "id": str(uuid.uuid4()),
                        "type": "entities",
                        "title": "Room Status Grid",
                        "config": {
                            "entities": {
                                "type": "entity",
                                "entityType": "DEVICE"
                            },
                            "columns": [
                                {
                                    "name": "name",
                                    "label": "Room",
                                    "width": "20%"
                                },
                                {
                                    "name": "temperature",
                                    "label": "Temperature",
                                    "width": "15%"
                                },
                                {
                                    "name": "occupancy",
                                    "label": "Occupancy",
                                    "width": "10%"
                                },
                                {
                                    "name": "hvac_mode",
                                    "label": "HVAC",
                                    "width": "10%"
                                },
                                {
                                    "name": "last_update",
                                    "label": "Last Update",
                                    "width": "20%"
                                },
                                {
                                    "name": "status",
                                    "label": "Status",
                                    "width": "15%"
                                }
                            ]
                        },
                        "sizeX": 12,
                        "sizeY": 8,
                        "row": 6,
                        "col": 0
                    },
                    {
                        "id": str(uuid.uuid4()),
                        "type": "alarm",
                        "title": "Active Alerts",
                        "config": {
                            "alarms": {
                                "type": "entity",
                                "entityType": "DEVICE"
                            },
                            "displayType": "table",
                            "alarmStatusFilter": {
                                "statusList": ["ACTIVE_UNACK", "ACTIVE_ACK"]
                            }
                        },
                        "sizeX": 12,
                        "sizeY": 4,
                        "row": 14,
                        "col": 0
                    }
                ]
            },
            "mobile_order": 0,
            "image": None,
            "created_timestamp": int(datetime.now().timestamp() * 1000)
        }
        
        dashboards.append(campus_dashboard)
        
        return dashboards
    
    def generate_all_configurations(self):
        """Generate all ThingsBoard configurations"""
        print("Generating ThingsBoard Phase 2 configurations...")
        
        # Generate devices
        devices = self.generate_device_registry()
        devices_file = self.output_dir / "devices.json"
        with open(devices_file, 'w') as f:
            json.dump(devices, f, indent=2)
        print(f"Generated {len(devices)} devices: {devices_file}")
        
        # Generate assets
        assets = self.generate_asset_hierarchy()
        assets_file = self.output_dir / "assets.json"
        with open(assets_file, 'w') as f:
            json.dump(assets, f, indent=2)
        print(f"Generated {len(assets)} assets: {assets_file}")
        
        # Generate relations
        relations = self.generate_entity_relations(devices, assets)
        relations_file = self.output_dir / "relations.json"
        with open(relations_file, 'w') as f:
            json.dump(relations, f, indent=2)
        print(f"Generated {len(relations)} relations: {relations_file}")
        
        # Generate rule chains
        rule_chains = self.generate_rule_chains()
        rule_chains_file = self.output_dir / "rule_chains.json"
        with open(rule_chains_file, 'w') as f:
            json.dump(rule_chains, f, indent=2)
        print(f"Generated {len(rule_chains)} rule chains: {rule_chains_file}")
        
        # Generate dashboards
        dashboards = self.generate_dashboards()
        dashboards_file = self.output_dir / "dashboards.json"
        with open(dashboards_file, 'w') as f:
            json.dump(dashboards, f, indent=2)
        print(f"Generated {len(dashboards)} dashboards: {dashboards_file}")
        
        # Generate summary
        summary = {
            "thingsboard_phase2": {
                "devices": {
                    "total": len(devices),
                    "mqtt_devices": len([d for d in devices if d["additional_info"]["protocol"] == "MQTT"]),
                    "coap_devices": len([d for d in devices if d["additional_info"]["protocol"] == "CoAP"]),
                    "device_profiles": list(self.device_profiles.keys())
                },
                "assets": {
                    "total": len(assets),
                    "campus": 1,
                    "buildings": 1,
                    "floors": 10,
                    "rooms": 200
                },
                "relations": len(relations),
                "rule_chains": len(rule_chains),
                "dashboards": len(dashboards),
                "hierarchy": "Campus → Building → Floor → Room → Device",
                "protocols": ["MQTT", "CoAP"],
                "features": [
                    "Real-time telemetry processing",
                    "Temperature and occupancy alerts",
                    "Asset hierarchy visualization",
                    "Protocol-agnostic device management",
                    "Rule-based automation"
                ]
            }
        }
        
        summary_file = self.output_dir / "thingsboard_summary.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"ThingsBoard Phase 2 configuration complete!")
        print(f"Summary saved: {summary_file}")

if __name__ == "__main__":
    setup = ThingsBoardPhase2Setup()
    setup.generate_all_configurations()
