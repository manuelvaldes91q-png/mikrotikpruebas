# Network Topology Orchestrator

This application allows you to design network topologies with MikroTik CHR and Cisco IOS nodes, and then deploy them using Docker containers.

## Architecture

- **Frontend**: React with React Flow for visual topology design
- **Backend**: Python/FastAPI for orchestrating Docker containers
- **Networking**: Linux bridge (`br-mgmt`) for management network access

## Features

1. Drag and drop MikroTik CHR and Cisco IOS nodes onto the canvas
2. Connect nodes to create links (creates veth pairs between containers)
3. Deploy topology to create Docker containers with proper network connections
4. Access MikroTik devices via WinBox (Layer 2 access through bridge)
5. Access Cisco devices via SSH/Telnet (to be implemented)

## Setup

### Prerequisites

- Docker installed and running
- MikroTik CHR Docker image (e.g., `mikrotik/chr:latest`)
- Node.js and Bun (for frontend)
- Python 3.10+ (for backend)

### Backend Setup

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Start the backend server:
   ```bash
   ./start.sh
   ```
   or
   ```bash
   python3 main.py
   ```

### Frontend Setup

1. Install frontend dependencies:
   ```bash
   bun install
   ```

2. Start the development server:
   ```bash
   bun run dev
   ```

## Usage

1. Open the application in your browser (typically at `http://localhost:3000`)
2. Use the sidebar to add MikroTik CHR or Cisco IOS nodes
3. Drag from the output handles of nodes to create connections
4. Click "Deploy Topology" to create the Docker containers
5. After deployment, you should be able to:
   - Use WinBox on your physical PC to discover and connect to MikroTik devices via the bridge
   - Use SSH/Telnet clients to connect to Cisco devices (requires additional configuration)

## Important Notes

- The MikroTik CHR containers require privileged mode to access hardware virtualization
- The management bridge (`br-mgmt`) is created automatically if it doesn't exist
- For Cisco nodes, additional work is needed to implement container creation and console access
- IP addresses are not automatically assigned; you may need to configure them manually or set up a DHCP server on the bridge

## Future Enhancements

- Add support for Cisco container creation and console access
- Implement IP address management (static assignment or DHCP)
- Add support for more node types and interface types
- Improve the UI to show container status and connection information
- Add ability to save/load topologies