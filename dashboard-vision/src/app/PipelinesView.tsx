"use client";

import React, { useCallback, useState } from 'react';
import ReactFlow, {
    MiniMap,
    Controls,
    Background,
    useNodesState,
    useEdgesState,
    addEdge,
    Connection,
    Edge
} from 'reactflow';
import 'reactflow/dist/style.css';
import { Agent } from '@/lib/types';

// Custom Node design to match AikraCore's theme
const nodeStyle = {
    background: '#0a0a0a',
    color: '#fff',
    border: '1px solid rgba(255, 255, 255, 0.1)',
    fontFamily: 'monospace',
    fontSize: '12px',
    padding: '10px 15px',
    borderRadius: '0px',
    boxShadow: '0 4px 6px -1px rgba(0,0,0,0.5)',
};

export function PipelinesView({ agents }: { agents: Agent[] }) {
    // Basic initial canvas
    const initialNodes = [
        { id: 'start', position: { x: 250, y: 50 }, data: { label: 'Incoming Message' }, style: { ...nodeStyle, borderColor: '#00D1FF' } },
        { id: 'agent_1', position: { x: 250, y: 150 }, data: { label: 'Agent: Router' }, style: nodeStyle },
        { id: 'agent_2', position: { x: 100, y: 250 }, data: { label: 'Agent: Support' }, style: nodeStyle },
        { id: 'agent_3', position: { x: 400, y: 250 }, data: { label: 'Agent: Booking' }, style: nodeStyle },
    ];

    const initialEdges = [
        { id: 'e-start-1', source: 'start', target: 'agent_1', animated: true, style: { stroke: '#555' } },
        { id: 'e-1-2', source: 'agent_1', target: 'agent_2', label: 'if intent == support', style: { stroke: '#555' } },
        { id: 'e-1-3', source: 'agent_1', target: 'agent_3', label: 'if intent == booking', style: { stroke: '#555' } },
    ];

    const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
    const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

    const onConnect = useCallback((params: Edge | Connection) => {
        setEdges((eds) => addEdge({ ...params, animated: true, style: { stroke: '#00D1FF' } }, eds));
    }, [setEdges]);

    return (
        <div className="h-full w-full flex flex-col p-8">
            <div className="flex items-end justify-between mb-6 shrink-0">
                <div>
                    <p className="font-mono text-[10px] text-[#555] tracking-[0.3em] mb-2">WORKFLOW_DAG</p>
                    <h2 className="text-3xl font-black italic tracking-tighter">Pipelines</h2>
                </div>
                <button
                    className="border border-white/10 bg-black hover:border-[#00D1FF]/50 px-4 py-2 font-mono text-xs transition-colors"
                >
                    Deploy Pipeline
                </button>
            </div>

            <div className="flex-1 glass relative rounded-none overflow-hidden" style={{ minHeight: '600px' }}>
                <ReactFlow
                    nodes={nodes}
                    edges={edges}
                    onNodesChange={onNodesChange}
                    onEdgesChange={onEdgesChange}
                    onConnect={onConnect}
                    fitView
                    proOptions={{ hideAttribution: true }}
                >
                    <Controls className="!bg-[#0a0a0a] !border-white/10 !text-white fill-white" />
                    <Background color="#222" gap={16} />
                </ReactFlow>
            </div>
        </div>
    );
}
