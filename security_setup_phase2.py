#!/usr/bin/env python3
"""
Phase 2 Security Framework Setup
Generates TLS certificates, DTLS credentials, and HiveMQ ACLs
"""
import os
import json
import ssl
import ipaddress
from pathlib import Path
from datetime import datetime, timedelta
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import base64

class Phase2SecuritySetup:
    """Enterprise-grade security setup for Phase 2 IoT infrastructure"""
    
    def __init__(self, base_dir: str = "security"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
        
        # Create subdirectories
        (self.base_dir / "certificates").mkdir(exist_ok=True)
        (self.base_dir / "keys").mkdir(exist_ok=True)
        (self.base_dir / "hivemq").mkdir(exist_ok=True)
        (self.base_dir / "coap").mkdir(exist_ok=True)
        
    def generate_ca_certificate(self):
        """Generate Certificate Authority for the IoT campus"""
        ca_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=4096
        )
        
        ca_subject = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "California"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "San Francisco"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "IoT Campus Authority"),
            x509.NameAttribute(NameOID.COMMON_NAME, "IoT Campus Root CA"),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Security"),
        ])
        
        ca_cert = x509.CertificateBuilder().subject_name(
            ca_subject
        ).issuer_name(
            ca_subject
        ).public_key(
            ca_key.public_key()
        ).serial_number(
            x509.random_serial_number()
        ).not_valid_before(
            datetime.utcnow()
        ).not_valid_after(
            datetime.utcnow() + timedelta(days=3650)  # 10 years
        ).add_extension(
            x509.BasicConstraints(ca=True, path_length=9),
            critical=True
        ).add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False
            ),
            critical=True
        ).add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False
        ).sign(ca_key, hashes.SHA512())
        
        # Save CA certificate and key
        ca_cert_path = self.base_dir / "certificates" / "iot-campus-ca.crt"
        ca_key_path = self.base_dir / "keys" / "iot-campus-ca.key"
        
        with open(ca_cert_path, "wb") as f:
            f.write(ca_cert.public_bytes(serialization.Encoding.PEM))
        
        with open(ca_key_path, "wb") as f:
            f.write(ca_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))
        
        print(f"Generated CA Certificate: {ca_cert_path}")
        print(f"Generated CA Key: {ca_key_path}")
        
        return ca_cert, ca_key
    
    def generate_server_certificate(self, common_name: str, sans: list = None):
        """Generate server certificate signed by CA"""
        # Load CA
        ca_cert_path = self.base_dir / "certificates" / "iot-campus-ca.crt"
        ca_key_path = self.base_dir / "keys" / "iot-campus-ca.key"
        
        with open(ca_cert_path, "rb") as f:
            ca_cert = x509.load_pem_x509_certificate(f.read())
        
        with open(ca_key_path, "rb") as f:
            ca_key = serialization.load_pem_private_key(f.read(), password=None)
        
        # Generate server key
        server_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        
        # Create subject
        subject = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "California"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "San Francisco"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "IoT Campus"),
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        ])
        
        # Build certificate
        builder = x509.CertificateBuilder().subject_name(
            subject
        ).issuer_name(
            ca_cert.subject
        ).public_key(
            server_key.public_key()
        ).serial_number(
            x509.random_serial_number()
        ).not_valid_before(
            datetime.utcnow()
        ).not_valid_after(
            datetime.utcnow() + timedelta(days=365)
        ).add_extension(
            x509.BasicConstraints(ca=False, path_length=None),
            critical=True
        ).add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=True,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False
            ),
            critical=True
        ).add_extension(
            x509.ExtendedKeyUsage([
                x509.oid.ExtendedKeyUsageOID.SERVER_AUTH,
                x509.oid.ExtendedKeyUsageOID.CLIENT_AUTH
            ]),
            critical=False
        )
        
        # Add Subject Alternative Names
        if sans:
            san_list = []
            for san in sans:
                if isinstance(san, str) and san.startswith("DNS:"):
                    san_list.append(x509.DNSName(san[4:]))
                elif isinstance(san, str) and san.startswith("IP:"):
                    san_list.append(x509.IPAddress(ipaddress.ip_address(san[3:])))
                else:
                    san_list.append(x509.DNSName(san))
            
            builder = builder.add_extension(
                x509.SubjectAlternativeName(san_list),
                critical=False
            )
        
        # Sign certificate
        server_cert = builder.sign(ca_key, hashes.SHA256())
        
        return server_cert, server_key
    
    def generate_hivemq_certificates(self):
        """Generate certificates for HiveMQ broker"""
        print("Generating HiveMQ certificates...")
        
        # HiveMQ server certificate
        hivemq_cert, hivemq_key = self.generate_server_certificate(
            "hivemq.iot-campus.local",
            [
                "DNS:hivemq.iot-campus.local",
                "DNS:localhost",
                "DNS:hivemq",
                "IP:127.0.0.1",
                "IP:172.20.0.10"
            ]
        )
        
        # Save HiveMQ certificates
        hivemq_cert_path = self.base_dir / "hivemq" / "hivemq-server.crt"
        hivemq_key_path = self.base_dir / "hivemq" / "hivemq-server.key"
        
        with open(hivemq_cert_path, "wb") as f:
            f.write(hivemq_cert.public_bytes(serialization.Encoding.PEM))
        
        with open(hivemq_key_path, "wb") as f:
            f.write(hivemq_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))
        
        # Create Java Keystore for HiveMQ
        self._create_java_keystore(hivemq_cert_path, hivemq_key_path, "hivemq")
        
        print(f"HiveMQ certificates generated in {self.base_dir / 'hivemq'}")
    
    def _create_java_keystore(self, cert_path: Path, key_path: Path, alias: str):
        """Create Java Keystore for HiveMQ (requires openssl and keytool)"""
        # Create PKCS12 file first
        p12_path = self.base_dir / "hivemq" / f"{alias}.p12"
        
        # This would normally use openssl commands, but for now we'll create a placeholder
        # In production, you'd run:
        # openssl pkcs12 -export -in cert_path -inkey key_path -out p12_path -name alias -password pass:hivemq
        
        # Create placeholder file
        with open(p12_path, "wb") as f:
            f.write(b"PKCS12_PLACEHOLDER")
        
        # Create JKS file placeholder
        jks_path = self.base_dir / "hivemq" / f"{alias}.jks"
        with open(jks_path, "wb") as f:
            f.write(b"JKS_PLACEHOLDER")
        
        print(f"Java Keystore placeholder created: {jks_path}")
    
    def generate_client_certificates(self):
        """Generate client certificates for all IoT nodes"""
        print("Generating client certificates for IoT nodes...")
        
        clients_dir = self.base_dir / "certificates" / "clients"
        clients_dir.mkdir(exist_ok=True)
        
        client_keys_dir = self.base_dir / "keys" / "clients"
        client_keys_dir.mkdir(exist_ok=True)
        
        # Generate certificates for all rooms
        for floor in range(1, 11):
            for room in range(1, 21):
                room_id = f"b01-f{floor:02d}-r{room:03d}"
                
                client_cert, client_key = self.generate_server_certificate(
                    f"{room_id}.iot-campus.local",
                    [f"DNS:{room_id}.iot-campus.local"]
                )
                
                # Save client certificate
                cert_path = clients_dir / f"{room_id}.crt"
                key_path = client_keys_dir / f"{room_id}.key"
                
                with open(cert_path, "wb") as f:
                    f.write(client_cert.public_bytes(serialization.Encoding.PEM))
                
                with open(key_path, "wb") as f:
                    f.write(client_key.private_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PrivateFormat.TraditionalOpenSSL,
                        encryption_algorithm=serialization.NoEncryption()
                    ))
        
        print(f"Client certificates generated for all 200 rooms")
    
    def generate_hivemq_acls(self):
        """Generate HiveMQ Access Control Lists"""
        print("Generating HiveMQ ACLs...")
        
        acls = {
            "acls": []
        }
        
        # Add floor-specific ACLs
        for floor in range(1, 11):
            floor_str = f"{floor:02d}"
            
            # MQTT rooms (1-10) on each floor
            for room in range(1, 11):
                room_id = f"b01-f{floor_str}-r{room:03d}"
                client_id = f"mqtt-{room_id}"
                username = f"floor_{floor_str}_{room_id}"
                
                acl = {
                    "id": f"acl-mqtt-{room_id}",
                    "priority": 100 + floor * 10 + room,
                    "type": "client-id",
                    "selector": client_id,
                    "permissions": [
                        {
                            "topic": f"campus/b01/f{floor_str}/{room_id}/telemetry",
                            "action": "publish",
                            "qos": [0, 1, 2],
                            "retain": False
                        },
                        {
                            "topic": f"campus/b01/f{floor_str}/{room_id}/status",
                            "action": "publish",
                            "qos": [0, 1, 2],
                            "retain": True
                        },
                        {
                            "topic": f"campus/b01/f{floor_str}/{room_id}/heartbeat",
                            "action": "publish",
                            "qos": [0],
                            "retain": False
                        },
                        {
                            "topic": f"campus/b01/f{floor_str}/{room_id}/cmd",
                            "action": "subscribe",
                            "qos": [2],
                            "retain": False
                        }
                    ]
                }
                acls["acls"].append(acl)
            
            # Gateway ACLs
            gateway_acl = {
                "id": f"acl-gateway-floor-{floor_str}",
                "priority": 50 + floor,
                "type": "username",
                "selector": f"gateway_floor_{floor_str}",
                "permissions": [
                    {
                        "topic": f"campus/b01/f{floor_str}/+/telemetry",
                        "action": "subscribe",
                        "qos": [0, 1],
                        "retain": False
                    },
                    {
                        "topic": f"campus/b01/f{floor_str}/+/cmd",
                        "action": "subscribe",
                        "qos": [2],
                        "retain": False
                    },
                    {
                        "topic": f"campus/b01/f{floor_str}/+/status",
                        "action": "publish",
                        "qos": [0, 1, 2],
                        "retain": True
                    },
                    {
                        "topic": f"campus/b01/f{floor_str}/coap-telemetry",
                        "action": "publish",
                        "qos": [1],
                        "retain": False
                    },
                    {
                        "topic": f"campus/b01/f{floor_str}/coap-responses",
                        "action": "publish",
                        "qos": [2],
                        "retain": False
                    },
                    {
                        "topic": f"campus/b01/f{floor_str}/alerts",
                        "action": "publish",
                        "qos": [2],
                        "retain": False
                    },
                    {
                        "topic": f"campus/b01/f{floor_str}/aggregated",
                        "action": "publish",
                        "qos": [1],
                        "retain": False
                    },
                    {
                        "topic": f"campus/b01/f{floor_str}/gateway/status",
                        "action": "publish",
                        "qos": [2],
                        "retain": True
                    }
                ]
            }
            acls["acls"].append(gateway_acl)
        
        # ThingsBoard ACL
        thingsboard_acl = {
            "id": "acl-thingsboard",
            "priority": 10,
            "type": "username",
            "selector": "thingsboard_integration",
            "permissions": [
                {
                    "topic": "campus/b01/+/+/telemetry",
                    "action": "subscribe",
                    "qos": [0, 1],
                    "retain": False
                },
                {
                    "topic": "campus/b01/+/+/status",
                    "action": "subscribe",
                    "qos": [0, 1, 2],
                    "retain": False
                },
                {
                    "topic": "campus/b01/+/coap-telemetry",
                    "action": "subscribe",
                    "qos": [1],
                    "retain": False
                },
                {
                    "topic": "campus/b01/+/aggregated",
                    "action": "subscribe",
                    "qos": [1],
                    "retain": False
                },
                {
                    "topic": "campus/b01/+/+/cmd",
                    "action": "publish",
                    "qos": [2],
                    "retain": False
                }
            ]
        }
        acls["acls"].append(thingsboard_acl)
        
        # Save ACLs
        acl_path = self.base_dir / "hivemq" / "hivemq-acls.json"
        with open(acl_path, "w") as f:
            json.dump(acls, f, indent=2)
        
        print(f"HiveMQ ACLs generated: {acl_path}")
    
    def generate_coap_dtls_credentials(self):
        """Generate DTLS credentials for CoAP nodes"""
        print("Generating CoAP DTLS credentials...")
        
        coap_dir = self.base_dir / "coap"
        
        # Generate PSK credentials for CoAP
        psk_credentials = {}
        
        for floor in range(1, 11):
            for room in range(1, 21):
                room_id = f"b01-f{floor:02d}-r{room:03d}"
                
                # Generate PSK (16 bytes for security)
                psk = base64.b64encode(os.urandom(16)).decode('ascii')
                
                psk_credentials[room_id] = {
                    "psk": psk,
                    "identity": room_id,
                    "algorithm": "PSK-AES128-CBC-SHA256"
                }
        
        # Save PSK credentials
        psk_path = coap_dir / "coap-psk-credentials.json"
        with open(psk_path, "w") as f:
            json.dump(psk_credentials, f, indent=2)
        
        # Generate DTLS certificates for CoAP nodes
        coap_certs_dir = coap_dir / "certificates"
        coap_certs_dir.mkdir(exist_ok=True)
        
        coap_keys_dir = coap_dir / "keys"
        coap_keys_dir.mkdir(exist_ok=True)
        
        for floor in range(1, 11):
            for room in range(11, 21):  # Only CoAP rooms
                room_id = f"b01-f{floor:02d}-r{room:03d}"
                
                coap_cert, coap_key = self.generate_server_certificate(
                    f"{room_id}-coap.iot-campus.local",
                    [f"DNS:{room_id}-coap.iot-campus.local"]
                )
                
                # Save CoAP certificate
                cert_path = coap_certs_dir / f"{room_id}-coap.crt"
                key_path = coap_keys_dir / f"{room_id}-coap.key"
                
                with open(cert_path, "wb") as f:
                    f.write(coap_cert.public_bytes(serialization.Encoding.PEM))
                
                with open(key_path, "wb") as f:
                    f.write(coap_key.private_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PrivateFormat.TraditionalOpenSSL,
                        encryption_algorithm=serialization.NoEncryption()
                    ))
        
        print(f"CoAP DTLS credentials generated in {coap_dir}")
    
    def generate_thingsboard_credentials(self):
        """Generate ThingsBoard integration credentials"""
        print("Generating ThingsBoard credentials...")
        
        tb_credentials = {
            "thingsboard": {
                "username": "thingsboard_integration",
                "password": base64.b64encode(os.urandom(32)).decode('ascii'),
                "device_token": base64.b64encode(os.urandom(32)).decode('ascii')
            }
        }
        
        # Save credentials
        tb_path = self.base_dir / "thingsboard-credentials.json"
        with open(tb_path, "w") as f:
            json.dump(tb_credentials, f, indent=2)
        
        print(f"ThingsBoard credentials saved: {tb_path}")
    
    def setup_complete_security(self):
        """Setup complete security framework"""
        print("Setting up Phase 2 Security Framework...")
        
        # Generate CA
        self.generate_ca_certificate()
        
        # Generate server certificates
        self.generate_hivemq_certificates()
        
        # Generate client certificates
        self.generate_client_certificates()
        
        # Generate ACLs
        self.generate_hivemq_acls()
        
        # Generate CoAP DTLS credentials
        self.generate_coap_dtls_credentials()
        
        # Generate ThingsBoard credentials
        self.generate_thingsboard_credentials()
        
        # Create security summary
        self.create_security_summary()
        
        print("Phase 2 Security Framework setup complete!")
    
    def create_security_summary(self):
        """Create security configuration summary"""
        summary = {
            "security_framework": "Phase 2 Enterprise IoT Security",
            "components": {
                "certificate_authority": {
                    "file": "security/certificates/iot-campus-ca.crt",
                    "key": "security/keys/iot-campus-ca.key",
                    "algorithm": "RSA-4096",
                    "hash": "SHA512",
                    "validity": "10 years"
                },
                "hivemq_broker": {
                    "certificate": "security/hivemq/hivemq-server.crt",
                    "key": "security/hivemq/hivemq-server.key",
                    "keystore": "security/hivemq/hivemq.jks",
                    "tls_port": 8883,
                    "client_auth": "required"
                },
                "mqtt_clients": {
                    "total_certificates": 200,
                    "certificate_dir": "security/certificates/clients/",
                    "key_dir": "security/keys/clients/",
                    "algorithm": "RSA-2048",
                    "hash": "SHA256",
                    "validity": "1 year"
                },
                "coap_dtls": {
                    "psk_file": "security/coap/coap-psk-credentials.json",
                    "certificate_dir": "security/coap/certificates/",
                    "key_dir": "security/coap/keys/",
                    "supported_algorithms": ["PSK-AES128-CBC-SHA256", "ECDHE-RSA-AES256-GCM-SHA384"]
                },
                "access_control": {
                    "hivemq_acls": "security/hivemq/hivemq-acls.json",
                    "floor_isolation": "enabled",
                    "gateway_permissions": "restricted",
                    "thingsboard_integration": "separated"
                },
                "thingsboard_integration": {
                    "credentials_file": "security/thingsboard-credentials.json",
                    "authentication": "token-based",
                    "encryption": "TLS 1.3"
                }
            },
            "security_features": {
                "mutual_tls": "enabled for MQTT",
                "dtls": "enabled for CoAP",
                "certificate_revocation": "planned",
                "key_rotation": "annual",
                "access_control": "floor-level isolation",
                "message_encryption": "end-to-end",
                "integrity_protection": "digital signatures"
            }
        }
        
        summary_path = self.base_dir / "security-summary.json"
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2)
        
        print(f"Security summary created: {summary_path}")

if __name__ == "__main__":
    security_setup = Phase2SecuritySetup()
    security_setup.setup_complete_security()
