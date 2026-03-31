import docker
import subprocess
import uuid
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Network Topology Orchestrator")
docker_client = docker.from_env()

# Bridge name for management network
MGMT_BRIDGE = "br-mgmt"

# Docker image for MikroTik CHR (user must have this image available)
MIKROTIK_IMAGE = "mikrotik/chr:latest"

# Pydantic models for request/response
class Node(BaseModel):
    id: str
    type: str  # "mikrotik" or "cisco"
    position: Dict[str, float]  # x, y coordinates

class Edge(BaseModel):
    id: str
    source: str  # node ID
    target: str  # node ID
    sourceHandle: str  # interface name on source node
    targetHandle: str  # interface name on target node

class Topology(BaseModel):
    nodes: List[Node]
    edges: List[Edge]

class DeployResponse(BaseModel):
    message: str
    containers: Dict[str, Any]
    management_ips: Dict[str, str]

def ensure_bridge_exists():
    """Ensure the management bridge exists and is up."""
    try:
        # Check if bridge exists
        subprocess.run(["ip", "link", "show", MGMT_BRIDGE], check=True, capture_output=True)
        logger.info(f"Bridge {MGMT_BRIDGE} already exists")
    except subprocess.CalledProcessError:
        # Create bridge
        logger.info(f"Creating bridge {MGMT_BRIDGE}")
        subprocess.run(["ip", "link", "add", MGMT_BRIDGE, "type", "bridge"], check=True)
        subprocess.run(["ip", "link", "set", "dev", MGMT_BRIDGE, "up"], check=True)
        logger.info(f"Bridge {MGMT_BRIDGE} created and brought up")

def create_mikrotik_container(node_id: int) -> Dict[str, Any]:
    """Create a MikroTik CHR container connected to the management bridge."""
    container_name = f"mikrotik_{node_id}_{uuid.uuid4().hex[:8]}"
    
    # Create container with no network initially
    container = docker_client.containers.create(
        image=MIKROTIK_IMAGE,
        name=container_name,
        hostname=container_name,
        detach=True,
        privileged=True,  # Required for MikroTik CHR to access hardware virtualization
        tty=True,
        stdin_open=True,
        # We'll add network interfaces later
        network_disabled=True
    )
    
    logger.info(f"Created MikroTik container {container_name}")
    
    # Start the container
    container.start()
    logger.info(f"Started MikroTik container {container_name}")
    
    # Connect container to management bridge via veth pair
    veth_host = f"veth_mgmt_{node_id}_{uuid.uuid4().hex[:6]}"
    veth_container = f"veth_mgmt_{node_id}_{uuid.uuid4().hex[:6]}"
    
    # Create veth pair
    subprocess.run(["ip", "link", "add", veth_host, "type", "veth", "peer", "name", veth_container], check=True)
    
    # Set container end of veth pair
    subprocess.run(["ip", "link", "set", veth_container, "netns", container.id], check=True)
    
    # Configure container interface (inside container)
    # Note: We're using nsenter to run commands in container's network namespace
    subprocess.run([
        "nsenter", "--target", str(container.attrs['State']['Pid']), "--net",
        "ip", "link", "set", "dev", veth_container, "name", "ether1"
    ], check=True)
    subprocess.run([
        "nsenter", "--target", str(container.attrs['State']['Pid']), "--net",
        "ip", "link", "set", "dev", "ether1", "up"
    ], check=True)
    
    # Configure host end of veth pair and attach to bridge
    subprocess.run(["ip", "link", "set", "dev", veth_host, "up"], check=True)
    subprocess.run(["ip", "link", "set", veth_host, "master", MGMT_BRIDGE], check=True)
    
    logger.info(f"Attached container {container_name} to bridge {MGMT_BRIDGE} via {veth_host}")
    
    # Get container IP address (optional, for debugging)
    # Note: MikroTik CHR doesn't have an IP by default until configured
    # We'll return the container ID and name for reference
    return {
        "id": container.id,
        "name": container.name,
        "status": container.status,
        "mgmt_interface": veth_host
    }

def create_veth_link(container1_id: str, container2_id: str, iface1_name: str, iface2_name: str) -> Dict[str, Any]:
    """Create a veth pair linking two containers."""
    veth_a = f"veth_link_{uuid.uuid4().hex[:6]}_a"
    veth_b = f"veth_link_{uuid.uuid4().hex[:6]}_b"
    
    # Create veth pair
    subprocess.run(["ip", "link", "add", veth_a, "type", "veth", "peer", "name", veth_b], check=True)
    
    # Attach first end to container1
    subprocess.run(["ip", "link", "set", veth_a, "netns", container1_id], check=True)
    subprocess.run([
        "nsenter", "--target", str(docker_client.containers.get(container1_id).attrs['State']['Pid']), "--net",
        "ip", "link", "set", "dev", veth_a, "name", iface1_name
    ], check=True)
    subprocess.run([
        "nsenter", "--target", str(docker_client.containers.get(container1_id).attrs['State']['Pid']), "--net",
        "ip", "link", "set", "dev", iface1_name, "up"
    ], check=True)
    
    # Attach second end to container2
    subprocess.run(["ip", "link", "set", veth_b, "netns", container2_id], check=True)
    subprocess.run([
        "nsenter", "--target", str(docker_client.containers.get(container2_id).attrs['State']['Pid']), "--net",
        "ip", "link", "set", "dev", veth_b, "name", iface2_name
    ], check=True)
    subprocess.run([
        "nsenter", "--target", str(docker_client.containers.get(container2_id).attrs['State']['Pid']), "--net",
        "ip", "link", "set", "dev", iface2_name, "up"
    ], check=True)
    
    logger.info(f"Created link between containers {container1_id[:8]} and {container2_id[:8]}: {iface1_name} <-> {iface2_name}")
    
    return {
        "veth_pair": (veth_a, veth_b),
        "interfaces": (iface1_name, iface2_name)
    }

@app.post("/deploy", response_model=DeployResponse)
async def deploy_topology(topology: Topology):
    """Deploy the network topology by creating containers and links."""
    try:
        # Ensure management bridge exists
        ensure_bridge_exists()
        
        # Track containers by node ID
        containers = {}
        container_objects = {}  # node_id -> container object
        
        # Create containers for each node
        for node in topology.nodes:
            if node.type == "mikrotik":
                # For simplicity, we're only handling MikroTik in this example
                # In a full implementation, we'd handle Cisco differently
                container_info = create_mikrotik_container(len(containers))
                containers[node.id] = container_info
                container_objects[node.id] = docker_client.containers.get(container_info["id"])
            else:
                raise HTTPException(status_code=400, detail=f"Unsupported node type: {node.type}")
        
        # Create links for each edge
        links = []
        for edge in topology.edges:
            source_container = container_objects[edge.source]
            target_container = container_objects[edge.target]
            
            # Determine interface names (simplified: use the handle from edge)
            iface1 = edge.sourceHandle or "ether2"  # Default to ether2 for first link
            iface2 = edge.targetHandle or "ether2"
            
            link_info = create_veth_link(
                source_container.id,
                target_container.id,
                iface1,
                iface2
            )
            links.append({
                "edge_id": edge.id,
                "source": edge.source,
                "target": edge.target,
                "link_info": link_info
            })
        
        # For now, we don't have IPs to return since MikroTik CHR doesn't get IP via DHCP in this setup
        # In a real implementation, we might run a DHCP server on the bridge or assign static IPs
        management_ips = {}
        for node_id, container_info in containers.items():
            # Placeholder - in reality, you'd need to inspect the container or use MikroTik API
            management_ips[node_id] = "DHCP/Static IP required"
        
        return DeployResponse(
            message=f"Successfully deployed {len(topology.nodes)} nodes and {len(topology.edges)} links",
            containers=containers,
            management_ips=management_ips
        )
    
    except Exception as e:
        logger.error(f"Error deploying topology: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    return {"message": "Network Topology Orchestrator API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)