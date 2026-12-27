
import { useState, useRef, useEffect } from "react";
import { Upload, FileText, AlertCircle, Loader2, Play, ChevronRight, Beaker } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import ReactMarkdown from "react-markdown";
import { cn } from "../lib/utils";
import CausalGraphViewer from "../components/CausalGraphViewer";

const BACKEND_URL = (import.meta as any).env?.VITE_API_URL || "http://localhost:8080";

interface Hypothesis {
    title: string;
    hypothesis: string;
    variables: { name: string; description: string; unit?: string }[];
    procedure_steps: string[];
    statistical_test: string;
    priority?: string;
    causal_graph?: any;  // Causal graph for this specific hypothesis
}

export default function ResearchLab() {
    const [file, setFile] = useState<File | null>(null);
    const [isDragging, setIsDragging] = useState(false);
    const [status, setStatus] = useState<"idle" | "uploading" | "analyzing" | "completed" | "error">("idle");
    const [logs, setLogs] = useState<string[]>([]);
    const [report, setReport] = useState<string>("");
    const [causalGraph, setCausalGraph] = useState<any>(null);
    const [allHypotheses, setAllHypotheses] = useState<Hypothesis[]>([]);
    const [selectedHypothesis, setSelectedHypothesis] = useState<number>(0);
    const [errorMsg, setErrorMsg] = useState("");
    const logsEndRef = useRef<HTMLDivElement>(null);

    // Auto-scroll logs
    useEffect(() => {
        if (logsEndRef.current) {
            logsEndRef.current.scrollIntoView({ behavior: "smooth" });
        }
    }, [logs]);

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(true);
    };

    const handleDragLeave = () => setIsDragging(false);

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            setFile(e.dataTransfer.files[0]);
        }
    };

    const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
        }
    };

    const startAnalysis = async () => {
        if (!file) return;

        setStatus("analyzing");
        setReport("");
        setCausalGraph(null);
        setAllHypotheses([]);
        setSelectedHypothesis(0);
        setErrorMsg("");
        setLogs(["Initiating connection to Chimera Engine..."]);

        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await fetch(`${BACKEND_URL}/analyze`, {
                method: "POST",
                body: formData,
            });

            if (!response.ok || !response.body) {
                throw new Error(response.statusText || "Network Error");
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                const chunk = decoder.decode(value, { stream: true });
                buffer += chunk;

                // Process lines properly (handle split chunks)
                const lines = buffer.split("\n\n");
                buffer = lines.pop() || ""; // Keep the last incomplete chunk

                for (const line of lines) {
                    if (line.startsWith("data: ")) {
                        const jsonStr = line.replace("data: ", "").trim();
                        try {
                            const data = JSON.parse(jsonStr);

                            if (data.type === "log") {
                                setLogs(prev => [...prev, data.message]);
                            } else if (data.type === "result") {
                                setReport(data.report);
                                if (data.causal_graph) {
                                    setCausalGraph(data.causal_graph);
                                }
                                // Parse all hypotheses from backend
                                if (data.all_hypotheses && Array.isArray(data.all_hypotheses)) {
                                    setAllHypotheses(data.all_hypotheses);
                                    setSelectedHypothesis(0);
                                }
                                setStatus("completed");
                                setLogs(prev => [...prev, `Analysis Complete. Generated ${data.all_hypotheses?.length || 1} hypotheses.`]);
                            } else if (data.type === "error") {
                                throw new Error(data.message);
                            }
                        } catch (e) {
                            console.error("Failed to parse SSE message", jsonStr, e);
                        }
                    }
                }
            }

        } catch (err: any) {
            console.error(err);
            setStatus("error");
            setErrorMsg(err.message || "Failed to connect to Chimera Backend.");
        }
    };

    return (
        <div className="flex flex-col h-full bg-background p-6 gap-6">
            <header className="flex items-center justify-between pb-4 border-b border-border/40">
                <div>
                    <h1 className="text-2xl font-bold bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent">
                        Research Workbench
                    </h1>
                    <p className="text-sm text-muted-foreground">Upload a paper to generate a Causal Experiment Blueprint.</p>
                </div>
                <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-primary/10 text-primary text-xs font-medium border border-primary/20">
                    <Loader2 className="animate-spin-slow w-3 h-3" />
                    <span>System Online</span>
                </div>
            </header>

            <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 gap-6 min-h-0">

                {/* LEFT COLUMN: Input & Logs */}
                <div className="flex flex-col gap-6">
                    {/* Upload Card */}
                    <div
                        className={cn(
                            "p-8 rounded-xl border-2 border-dashed transition-all cursor-pointer flex flex-col items-center justify-center text-center group",
                            isDragging ? "border-primary bg-primary/5" : "border-border hover:border-primary/50 hover:bg-muted/30",
                            status === "analyzing" && "opacity-50 pointer-events-none"
                        )}
                        onDragOver={handleDragOver}
                        onDragLeave={handleDragLeave}
                        onDrop={handleDrop}
                        onClick={() => document.getElementById("file-upload")?.click()}
                    >
                        <input
                            id="file-upload"
                            type="file"
                            accept=".pdf"
                            className="hidden"
                            onChange={handleFileSelect}
                        />

                        <div className="w-16 h-16 rounded-full bg-muted flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
                            {file ? <FileText className="w-8 h-8 text-primary" /> : <Upload className="w-8 h-8 text-muted-foreground" />}
                        </div>

                        {file ? (
                            <div>
                                <p className="font-semibold text-foreground">{file.name}</p>
                                <p className="text-sm text-muted-foreground">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                            </div>
                        ) : (
                            <div>
                                <p className="font-semibold text-foreground">Drop Research PDF here</p>
                                <p className="text-sm text-muted-foreground">or click to browse</p>
                            </div>
                        )}
                    </div>

                    <button
                        onClick={startAnalysis}
                        disabled={!file || status === "analyzing"}
                        className="w-full py-4 rounded-xl bg-primary text-primary-foreground font-bold text-lg hover:opacity-90 transition-opacity disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-lg shadow-primary/10"
                    >
                        {status === "analyzing" ? (
                            <>
                                <Loader2 className="animate-spin" /> Analyzing...
                            </>
                        ) : (
                            <>
                                <Play fill="currentColor" /> Initialize Analysis
                            </>
                        )}
                    </button>

                    {/* Console Logs */}
                    <div className="flex-1 bg-black/40 rounded-xl border border-border p-4 font-mono text-sm overflow-hidden flex flex-col">
                        <div className="text-xs text-muted-foreground mb-2 flex items-center gap-2 border-b border-white/5 pb-2">
                            <span className="w-2 h-2 rounded-full bg-accent"></span>
                            REASONING_LOGS
                        </div>
                        <div className="flex-1 overflow-auto space-y-2 pr-2 custom-scrollbar">
                            <AnimatePresence>
                                {logs.map((log, i) => (
                                    <motion.div
                                        key={i}
                                        initial={{ opacity: 0, x: -10 }}
                                        animate={{ opacity: 1, x: 0 }}
                                        className="flex items-start gap-2"
                                    >
                                        <span className="text-green-500/50 mt-[3px]">➜</span>
                                        <span className={i === logs.length - 1 ? "text-green-400" : "text-muted-foreground"}>
                                            {log}
                                        </span>
                                    </motion.div>
                                ))}
                            </AnimatePresence>
                            <div ref={logsEndRef} />
                        </div>
                    </div>
                </div>

                {/* RIGHT COLUMN: Output Report */}
                <div className="bg-card rounded-xl border border-border p-6 overflow-hidden flex flex-col relative">
                    {status === "idle" && (
                        <div className="absolute inset-0 flex flex-col items-center justify-center text-muted-foreground/30 pointer-events-none">
                            <FileText className="w-24 h-24 mb-4 opacity-20" />
                            <p className="text-xl font-medium">Waiting for Input...</p>
                        </div>
                    )}

                    {status === "error" && (
                        <div className="absolute inset-0 flex flex-col items-center justify-center text-destructive p-8 text-center bg-card z-10">
                            <AlertCircle className="w-16 h-16 mb-4" />
                            <h3 className="text-xl font-bold mb-2">Analysis Failed</h3>
                            <p>{errorMsg}</p>
                            <button onClick={() => setStatus("idle")} className="mt-6 px-6 py-2 bg-muted rounded-lg text-foreground text-sm hover:bg-muted/80">
                                Reset
                            </button>
                        </div>
                    )}

                    <div className="flex-1 overflow-auto pr-2">
                        {(report || causalGraph || allHypotheses.length > 0) && (
                            <motion.div
                                initial={{ opacity: 0 }}
                                animate={{ opacity: 1 }}
                                className="space-y-6"
                            >
                                {/* RENDER CAUSAL GRAPH IF AVAILABLE */}
                                {causalGraph && (
                                    <div className="p-4 border border-border/50 rounded-xl bg-card/50">
                                        <h2 className="text-lg font-semibold mb-4 text-accent-foreground">Causal Architecture (Gemini 3.0)</h2>
                                        <CausalGraphViewer data={causalGraph} />
                                    </div>
                                )}

                                {/* HYPOTHESES TABS */}
                                {allHypotheses.length > 0 && (
                                    <div className="space-y-4">
                                        <h2 className="text-xl font-bold text-primary flex items-center gap-2">
                                            <Beaker className="w-5 h-5" />
                                            Generated Hypotheses ({allHypotheses.length})
                                        </h2>

                                        {/* Tab Navigation */}
                                        <div className="flex gap-2 flex-wrap">
                                            {allHypotheses.map((_, idx) => (
                                                <button
                                                    key={idx}
                                                    onClick={() => setSelectedHypothesis(idx)}
                                                    className={cn(
                                                        "px-4 py-2 rounded-lg text-sm font-medium transition-all",
                                                        selectedHypothesis === idx
                                                            ? "bg-primary text-primary-foreground shadow-lg shadow-primary/20"
                                                            : "bg-muted hover:bg-muted/80 text-muted-foreground"
                                                    )}
                                                >
                                                    Hypothesis {idx + 1}
                                                </button>
                                            ))}
                                        </div>

                                        {/* Selected Hypothesis Card */}
                                        <AnimatePresence mode="wait">
                                            <motion.div
                                                key={selectedHypothesis}
                                                initial={{ opacity: 0, y: 10 }}
                                                animate={{ opacity: 1, y: 0 }}
                                                exit={{ opacity: 0, y: -10 }}
                                                className="p-6 rounded-xl border border-border bg-card/80 space-y-4"
                                            >
                                                {/* Header with Priority Badge */}
                                                <div className="flex items-start justify-between gap-4">
                                                    <h3 className="text-lg font-bold text-foreground">
                                                        {allHypotheses[selectedHypothesis]?.title || `Hypothesis ${selectedHypothesis + 1}`}
                                                    </h3>
                                                    {allHypotheses[selectedHypothesis]?.priority && (
                                                        <span className={cn(
                                                            "px-3 py-1 rounded-full text-xs font-bold uppercase",
                                                            allHypotheses[selectedHypothesis].priority === "HIGH" && "bg-red-500/20 text-red-400 border border-red-500/30",
                                                            allHypotheses[selectedHypothesis].priority === "MEDIUM" && "bg-yellow-500/20 text-yellow-400 border border-yellow-500/30",
                                                            allHypotheses[selectedHypothesis].priority === "LOW" && "bg-green-500/20 text-green-400 border border-green-500/30"
                                                        )}>
                                                            {allHypotheses[selectedHypothesis].priority}
                                                        </span>
                                                    )}
                                                </div>

                                                {/* Hypothesis Statement */}
                                                <div className="p-4 bg-primary/5 rounded-lg border border-primary/10">
                                                    <p className="text-muted-foreground leading-relaxed italic">
                                                        "{allHypotheses[selectedHypothesis]?.hypothesis}"
                                                    </p>
                                                </div>

                                                {/* Variables */}
                                                {allHypotheses[selectedHypothesis]?.variables?.length > 0 && (
                                                    <div>
                                                        <h4 className="text-sm font-semibold text-accent-foreground mb-2 flex items-center gap-2">
                                                            <ChevronRight className="w-4 h-4" /> Variables
                                                        </h4>
                                                        <ul className="space-y-2">
                                                            {allHypotheses[selectedHypothesis].variables.map((v, i) => (
                                                                <li key={i} className="flex items-start gap-2 text-sm text-muted-foreground">
                                                                    <span className="font-medium text-foreground">{v.name}:</span>
                                                                    <span>{v.description} {v.unit && `(${v.unit})`}</span>
                                                                </li>
                                                            ))}
                                                        </ul>
                                                    </div>
                                                )}

                                                {/* Procedure Steps */}
                                                {allHypotheses[selectedHypothesis]?.procedure_steps?.length > 0 && (
                                                    <div>
                                                        <h4 className="text-sm font-semibold text-accent-foreground mb-2 flex items-center gap-2">
                                                            <ChevronRight className="w-4 h-4" /> Procedure
                                                        </h4>
                                                        <ol className="list-decimal pl-5 space-y-1 text-sm text-muted-foreground">
                                                            {allHypotheses[selectedHypothesis].procedure_steps.map((step, i) => (
                                                                <li key={i}>{step}</li>
                                                            ))}
                                                        </ol>
                                                    </div>
                                                )}

                                                {/* Statistical Test */}
                                                {allHypotheses[selectedHypothesis]?.statistical_test && (
                                                    <div className="flex items-center gap-2 text-sm">
                                                        <span className="font-medium text-accent-foreground">Statistical Test:</span>
                                                        <span className="px-2 py-1 bg-accent/20 text-accent-foreground rounded text-xs font-mono">
                                                            {allHypotheses[selectedHypothesis].statistical_test}
                                                        </span>
                                                    </div>
                                                )}

                                                {/* Causal Graph for this Hypothesis */}
                                                {allHypotheses[selectedHypothesis]?.causal_graph && (
                                                    <div className="mt-4 pt-4 border-t border-border/50">
                                                        <h4 className="text-sm font-semibold text-accent-foreground mb-3 flex items-center gap-2">
                                                            <ChevronRight className="w-4 h-4" /> Causal Architecture
                                                        </h4>
                                                        <CausalGraphViewer data={allHypotheses[selectedHypothesis].causal_graph} />
                                                    </div>
                                                )}
                                            </motion.div>
                                        </AnimatePresence>
                                    </div>
                                )}

                                {/* Fallback to Markdown Report if no hypotheses */}
                                {allHypotheses.length === 0 && report && (
                                    <ReactMarkdown
                                        components={{
                                            h1: ({ ...props }) => <h1 className="text-3xl font-bold mb-6 text-primary border-b border-primary/20 pb-2" {...props} />,
                                            h2: ({ ...props }) => <h2 className="text-xl font-semibold mt-8 mb-4 text-accent-foreground flex items-center gap-2" {...props} />,
                                            p: ({ ...props }) => <p className="mb-4 text-muted-foreground leading-relaxed" {...props} />,
                                            ul: ({ ...props }) => <ul className="list-disc pl-6 mb-4 space-y-2 text-muted-foreground" {...props} />,
                                            li: ({ ...props }) => <li className="pl-1" {...props} />,
                                            strong: ({ ...props }) => <strong className="text-foreground font-semibold" {...props} />
                                        }}
                                    >
                                        {report}
                                    </ReactMarkdown>
                                )}
                            </motion.div>
                        )}
                    </div>
                </div>

            </div>
        </div>
    );
}
