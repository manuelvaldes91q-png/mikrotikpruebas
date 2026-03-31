import React, { useState, useRef, useCallback } from 'react';
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  Node,
  Edge,
  Connection,
  Position,
  useReactFlow,
  NodeChange,
  EdgeChange,
  OnNodesChange,
  OnEdgesChange,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';

// Define node types
const nodeTypes = {
  mikrotik: () => (
    <div className="w-24 h-24 bg-blue-600 rounded flex items-center justify-center text-white">
      CHR
    </div>
  ),
  cisco: () => (
    <div className="w-24 h-24 bg-red-600 rounded flex items-center justify-center text-white">
      IOS
    </div>
  ),
};

// Define edge type
const edgeType = () => (
  <>
    <div className="absolute -top-2 -left-2 w-4 h-4 bg-green-500 rounded-full" />
    <div className="absolute -top-2 -right-2 w-4 h-4 bg-green-500 rounded-full" />
  </>
);

export default function NetworkCanvas() {
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [nodeIdCounter, setNodeIdCounter] = useState(0);
  const [edgeIdCounter, setEdgeIdCounter] = useState(0);
  const reactFlowRef = useRef<any>(null);
  const { addEdge } = useReactFlow();

  const onNodesChange: OnNodesChange = (changes) => {
    setNodes((nds) => {
      const newNodes = [...nds];
      changes.forEach((change) => {
        if (change.type === 'position') {
          const node = newNodes.find((n) => n.id === change.id);
          if (node) {
            node.position = change.position || node.position;
          }
        }
        if (change.type === 'remove') {
          const index = newNodes.findIndex((node) => node.id === change.id);
          if (index >= 0) {
            newNodes.splice(index, 1);
          }
        }
      });
      return newNodes;
    });
  };

  const onEdgesChange: OnEdgesChange = (changes) => {
    setEdges((eds) => {
      const newEdges = [...eds];
      changes.forEach((change) => {
        if (change.type === 'remove') {
          const index = newEdges.findIndex((edge) => edge.id === change.id);
          if (index >= 0) {
            newEdges.splice(index, 1);
          }
        }
      });
      return newEdges;
    });
  };

  // Add MikroTik node
  const addMikrotikNode = useCallback(() => {
    const newNode = {
      id: `mikrotik-${nodeIdCounter}`,
      type: 'mikrotik',
      position: { x: 250, y: 100 + nodeIdCounter * 100 },
      data: { label: 'MikroTik CHR' },
    };
    setNodes((nds) => [...nds, newNode]);
    setNodeIdCounter((prev) => prev + 1);
  }, [nodeIdCounter]);

  // Add Cisco node
  const addCiscoNode = useCallback(() => {
    const newNode = {
      id: `cisco-${nodeIdCounter}`,
      type: 'cisco',
      position: { x: 500, y: 100 + nodeIdCounter * 100 },
      data: { label: 'Cisco IOS' },
    };
    setNodes((nds) => [...nds, newNode]);
    setNodeIdCounter((prev) => prev + 1);
  }, [nodeIdCounter]);

  // Handle connection
  const onConnect = (connection: Connection) => {
    setEdgeIdCounter((prev) => prev + 1);
    const newEdge = {
      id: `edge-${edgeIdCounter}`,
      source: connection.source,
      target: connection.target,
      sourceHandle: connection.sourceHandle,
      targetHandle: connection.targetHandle,
    };
    setEdges((eds) => [...eds, newEdge]);
    addEdge(newEdge);
  };

  // Deploy topology
  const deployTopology = async () => {
    try {
      const response = await fetch('http://localhost:8000/deploy', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          nodes: nodes.map((node) => ({
            id: node.id,
            type: node.type,
            position: node.position,
          })),
          edges: edges.map((edge) => ({
            id: edge.id,
            source: edge.source,
            target: edge.target,
            sourceHandle: edge.sourceHandle,
            targetHandle: edge.targetHandle,
          })),
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const result = await response.json();
      console.log('Deployment successful:', result);
      alert('Topology deployed successfully! Check your WinBox/SSH client.');
    } catch (error) {
      console.error('Deployment failed:', error);
      alert(`Deployment failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  };

  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <div className="w-64 bg-gray-800 text-white p-4">
        <h2 className="text-xl font-bold mb-4">Network Devices</h2>
        <button
          onClick={addMikrotikNode}
          className="w-full mb-2 p-2 bg-blue-500 hover:bg-blue-600 rounded"
        >
          Add MikroTik CHR
        </button>
        <button
          onClick={addCiscoNode}
          className="w-full mb-4 p-2 bg-red-500 hover:bg-red-600 rounded"
        >
          Add Cisco IOS
        </button>
        <button
          onClick={deployTopology}
          className="w-full p-2 bg-green-500 hover:bg-green-600 rounded"
        >
          Deploy Topology
        </button>
      </div>

      {/* Main Canvas */}
      <div className="flex-1">
        <ReactFlow
          ref={reactFlowRef}
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          nodeTypes={nodeTypes}
          edgeTypes={{ default: edgeType }}
          connectionMode="strict"
          snapToGrid={true}
          snapGrid={[15, 15]}
          minZoom={0.5}
          maxZoom={2}
          defaultZoom={1}
          defaultPosition={{ x: 0, y: 0 }}
          zoomOnScroll={true}
          panOnScroll={true}
          panOnDrag={true}
          zoomOnPinch={true}
        >
          <Background />
          <Controls />
          <MiniMap />
        </ReactFlow>
      </div>
    </div>
  );
}