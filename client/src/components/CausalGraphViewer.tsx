
import { useCallback, useEffect } from 'react';

// ... lines 4-123 ...

<MiniMap style={{ background: '#0f172a' }} nodeColor={(_n) => '#334155'} />
import ReactFlow, {
    MiniMap,
    Controls,
    Background,
    useNodesState,
    useEdgesState,
    addEdge,
    Connection,
    Edge,
    Node,
    MarkerType,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { motion } from 'framer-motion';

// Types matching Backend Schema
interface CausalNodeData {
    name: string;
    variable_type: "TREATMENT" | "OUTCOME" | "CONFOUNDER" | "COLLIDER" | "MEDIATOR" | "COVARIATE" | "UNMEASURED_CONFOUNDER";
    description: string;
}

interface BackendCausalGraph {
    nodes: CausalNodeData[];
    edges: { source: string; target: string; description: string }[];
    identified_confounders: string[];
    validity_assessment: string;
}

const nodeColorMap: Record<string, string> = {
    TREATMENT: '#3b82f6', // blue-500
    OUTCOME: '#10b981',   // emerald-500
    CONFOUNDER: '#ef4444', // red-500 (Alert!)
    COLLIDER: '#f59e0b',   // amber-500
    MEDIATOR: '#8b5cf6',   // violet-500
    COVARIATE: '#64748b',  // slate-500
    UNMEASURED_CONFOUNDER: '#db2777', // pink-600
};

export default function CausalGraphViewer({ data }: { data: BackendCausalGraph }) {
    const [nodes, setNodes, onNodesChange] = useNodesState([]);
    const [edges, setEdges, onEdgesChange] = useEdgesState([]);

    // Transform Backend Data to ReactFlow Format
    useEffect(() => {
        if (!data) return;

        // 1. Create Nodes
        // Simple layout strategy: Organize by type or just circle layout
        const newNodes: Node[] = data.nodes.map((n, i) => {
            // Basic positioning logic
            let x = 250;
            let y = i * 100;

            if (n.variable_type === 'TREATMENT') { x = 100; y = 200; }
            if (n.variable_type === 'OUTCOME') { x = 500; y = 200; }
            if (n.variable_type === 'CONFOUNDER') { x = 300; y = 50; } // Top center

            return {
                id: n.name,
                type: 'default', // Using default for simplicity, can be custom
                data: { label: `${n.name} (${n.variable_type})` },
                position: { x, y },
                style: {
                    background: '#1e293b',
                    color: '#f8fafc',
                    border: `2px solid ${nodeColorMap[n.variable_type] || '#fff'}`,
                    borderRadius: '8px',
                    padding: '10px',
                    width: 150,
                    fontSize: '12px'
                },
            };
        });

        // 2. Create Edges
        const newEdges: Edge[] = data.edges.map((e, i) => ({
            id: `e${i}`,
            source: e.source,
            target: e.target,
            label: e.description,
            animated: true,
            style: { stroke: '#94a3b8' },
            labelStyle: { fill: '#94a3b8', fontSize: 10 },
            markerEnd: {
                type: MarkerType.ArrowClosed,
                color: '#94a3b8',
            },
        }));

        setNodes(newNodes);
        setEdges(newEdges);
    }, [data, setNodes, setEdges]);

    const onConnect = useCallback((params: Connection) => setEdges((eds) => addEdge(params, eds)), [setEdges]);

    return (
        <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="w-full h-[500px] bg-slate-900/50 rounded-xl border border-border overflow-hidden relative shadow-2xl"
        >
            <div className="absolute top-4 left-4 z-10 bg-black/80 backdrop-blur px-3 py-1 rounded text-xs text-muted-foreground border border-white/10">
                Interactive Causal DAG
            </div>

            {data.identified_confounders.length > 0 && (
                <div className="absolute top-4 right-4 z-10 bg-red-500/10 backdrop-blur px-4 py-2 rounded text-xs text-red-400 border border-red-500/20 font-bold animate-pulse">
                    ⚠️ Confounders Detected: {data.identified_confounders.join(", ")}
                </div>
            )}

            <ReactFlow
                nodes={nodes}
                edges={edges}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                onConnect={onConnect}
                fitView
            >
                <Controls />
                <MiniMap style={{ background: '#0f172a' }} nodeColor={(n) => '#334155'} />
                <Background gap={12} size={1} />
            </ReactFlow>
        </motion.div>
    );
}
