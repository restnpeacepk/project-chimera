/**
 * ProjectDashboard - Upload papers, view ingestion progress, analyze
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
    ArrowLeft,
    Upload,
    FileText,
    Loader2,
    CheckCircle,
    XCircle,
    Clock,
    Play,
    RefreshCw,
    Trash2,
    Beaker
} from 'lucide-react';
import { cn } from '../lib/utils';

interface Paper {
    id: string;
    filename: string;
    title: string | null;
    status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
    page_count: number | null;
    error_message: string | null;
    created_at: string;
}

interface Project {
    id: string;
    name: string;
    description: string | null;
    paper_count: number;
}

const API_BASE = (import.meta as any).env.VITE_API_URL || 'http://localhost:8000';

export default function ProjectDashboard() {
    const { projectId } = useParams<{ projectId: string }>();
    const [project, setProject] = useState<Project | null>(null);
    const [papers, setPapers] = useState<Paper[]>([]);
    const [loading, setLoading] = useState(true);
    const [uploading, setUploading] = useState(false);
    const [ingesting, setIngesting] = useState(false);
    const [isDragging, setIsDragging] = useState(false);
    const [ingestionLogs, setIngestionLogs] = useState<string[]>([]);
    const fileInputRef = useRef<HTMLInputElement>(null);

    useEffect(() => {
        if (projectId) {
            fetchProject();
            fetchPapers();
        }
    }, [projectId]);

    const fetchProject = async () => {
        try {
            const response = await fetch(`${API_BASE}/api/projects/${projectId}`);
            const data = await response.json();
            setProject(data);
        } catch (error) {
            console.error('Failed to fetch project:', error);
        }
    };

    const fetchPapers = async () => {
        try {
            const response = await fetch(`${API_BASE}/api/projects/${projectId}/papers`);
            const data = await response.json();
            setPapers(data.papers || []);
        } catch (error) {
            console.error('Failed to fetch papers:', error);
        } finally {
            setLoading(false);
        }
    };

    const handleDrop = useCallback(async (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);

        const files = Array.from(e.dataTransfer.files).filter(
            f => f.type === 'application/pdf'
        );

        if (files.length > 0) {
            await uploadFiles(files);
        }
    }, [projectId]);

    const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const files = Array.from(e.target.files || []);
        if (files.length > 0) {
            await uploadFiles(files);
        }
    };

    const uploadFiles = async (files: File[]) => {
        setUploading(true);

        const formData = new FormData();
        files.forEach(file => formData.append('files', file));

        try {
            const response = await fetch(`${API_BASE}/api/projects/${projectId}/papers`, {
                method: 'POST',
                body: formData
            });
            const newPapers = await response.json();
            setPapers(prev => [...newPapers, ...prev]);
        } catch (error) {
            console.error('Failed to upload papers:', error);
        } finally {
            setUploading(false);
            if (fileInputRef.current) {
                fileInputRef.current.value = '';
            }
        }
    };

    const startIngestion = async () => {
        setIngesting(true);
        setIngestionLogs([]);

        try {
            const response = await fetch(`${API_BASE}/api/projects/${projectId}/ingest`, {
                method: 'POST'
            });

            const reader = response.body?.getReader();
            const decoder = new TextDecoder();

            if (reader) {
                while (true) {
                    const { done, value } = await reader.read();
                    if (done) break;

                    const text = decoder.decode(value);
                    const lines = text.split('\n').filter(l => l.startsWith('data: '));

                    for (const line of lines) {
                        try {
                            const data = JSON.parse(line.replace('data: ', ''));

                            if (data.type === 'log') {
                                setIngestionLogs(prev => [...prev, data.message]);
                            } else if (data.type === 'paper_complete') {
                                // Refresh paper status
                                fetchPapers();
                            } else if (data.type === 'paper_failed') {
                                setIngestionLogs(prev => [...prev, `❌ ${data.error}`]);
                                fetchPapers();
                            } else if (data.type === 'complete') {
                                setIngestionLogs(prev => [...prev, `✅ Ingestion complete! ${data.completed}/${data.total} papers processed.`]);
                            }
                        } catch (e) {
                            console.error('Failed to parse SSE:', e);
                        }
                    }
                }
            }
        } catch (error) {
            console.error('Ingestion failed:', error);
            setIngestionLogs(prev => [...prev, `❌ Ingestion failed: ${error}`]);
        } finally {
            setIngesting(false);
            fetchPapers();
        }
    };

    const retryPaper = async (paperId: string) => {
        try {
            await fetch(`${API_BASE}/api/projects/${projectId}/papers/${paperId}/retry`, {
                method: 'POST'
            });
            fetchPapers();
        } catch (error) {
            console.error('Failed to retry paper:', error);
        }
    };

    const deletePaper = async (paperId: string) => {
        if (!confirm('Delete this paper?')) return;

        try {
            await fetch(`${API_BASE}/api/projects/${projectId}/papers/${paperId}`, {
                method: 'DELETE'
            });
            setPapers(papers.filter(p => p.id !== paperId));
        } catch (error) {
            console.error('Failed to delete paper:', error);
        }
    };

    const pendingCount = papers.filter(p => p.status === 'PENDING').length;
    const completedCount = papers.filter(p => p.status === 'COMPLETED').length;
    const failedCount = papers.filter(p => p.status === 'FAILED').length;

    const statusIcon = (status: Paper['status']) => {
        switch (status) {
            case 'COMPLETED':
                return <CheckCircle className="w-4 h-4 text-green-500" />;
            case 'FAILED':
                return <XCircle className="w-4 h-4 text-red-500" />;
            case 'PROCESSING':
                return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />;
            default:
                return <Clock className="w-4 h-4 text-muted-foreground" />;
        }
    };

    if (loading) {
        return (
            <div className="min-h-screen bg-background flex items-center justify-center">
                <Loader2 className="w-8 h-8 animate-spin text-primary" />
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-background p-8">
            <div className="max-w-6xl mx-auto">
                {/* Header */}
                <div className="flex items-center gap-4 mb-8">
                    <Link to="/projects" className="p-2 hover:bg-muted rounded-lg transition-colors">
                        <ArrowLeft className="w-5 h-5 text-muted-foreground" />
                    </Link>
                    <div className="flex-1">
                        <h1 className="text-2xl font-bold text-foreground">{project?.name}</h1>
                        {project?.description && (
                            <p className="text-muted-foreground">{project.description}</p>
                        )}
                    </div>
                    <div className="flex items-center gap-3">
                        {pendingCount > 0 && (
                            <motion.button
                                whileHover={{ scale: 1.02 }}
                                whileTap={{ scale: 0.98 }}
                                onClick={startIngestion}
                                disabled={ingesting}
                                className={cn(
                                    "flex items-center gap-2 px-4 py-2 rounded-lg font-medium",
                                    ingesting
                                        ? "bg-muted text-muted-foreground"
                                        : "bg-primary text-primary-foreground shadow-lg shadow-primary/20"
                                )}
                            >
                                {ingesting ? (
                                    <Loader2 className="w-5 h-5 animate-spin" />
                                ) : (
                                    <Play className="w-5 h-5" />
                                )}
                                {ingesting ? 'Processing...' : `Process ${pendingCount} Papers`}
                            </motion.button>
                        )}
                        {completedCount > 0 && (
                            <Link
                                to={`/projects/${projectId}/analyze`}
                                className="flex items-center gap-2 px-4 py-2 bg-accent text-accent-foreground rounded-lg font-medium hover:bg-accent/80 transition-colors"
                            >
                                <Beaker className="w-5 h-5" />
                                Analyze
                            </Link>
                        )}
                    </div>
                </div>

                {/* Status Bar */}
                <div className="grid grid-cols-4 gap-4 mb-6">
                    <div className="bg-card border border-border rounded-lg p-4">
                        <div className="text-2xl font-bold text-foreground">{papers.length}</div>
                        <div className="text-sm text-muted-foreground">Total Papers</div>
                    </div>
                    <div className="bg-card border border-border rounded-lg p-4">
                        <div className="text-2xl font-bold text-yellow-500">{pendingCount}</div>
                        <div className="text-sm text-muted-foreground">Pending</div>
                    </div>
                    <div className="bg-card border border-border rounded-lg p-4">
                        <div className="text-2xl font-bold text-green-500">{completedCount}</div>
                        <div className="text-sm text-muted-foreground">Completed</div>
                    </div>
                    <div className="bg-card border border-border rounded-lg p-4">
                        <div className="text-2xl font-bold text-red-500">{failedCount}</div>
                        <div className="text-sm text-muted-foreground">Failed</div>
                    </div>
                </div>

                {/* Upload Area */}
                <div
                    onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
                    onDragLeave={() => setIsDragging(false)}
                    onDrop={handleDrop}
                    onClick={() => fileInputRef.current?.click()}
                    className={cn(
                        "border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all mb-6",
                        isDragging
                            ? "border-primary bg-primary/5"
                            : "border-border hover:border-primary/50 hover:bg-muted/50"
                    )}
                >
                    <input
                        ref={fileInputRef}
                        type="file"
                        accept=".pdf"
                        multiple
                        onChange={handleFileSelect}
                        className="hidden"
                    />
                    {uploading ? (
                        <div className="flex items-center justify-center gap-3">
                            <Loader2 className="w-6 h-6 animate-spin text-primary" />
                            <span className="text-foreground">Uploading...</span>
                        </div>
                    ) : (
                        <>
                            <Upload className="w-10 h-10 mx-auto text-muted-foreground mb-3" />
                            <p className="text-foreground font-medium">
                                Drag & drop PDF files here
                            </p>
                            <p className="text-sm text-muted-foreground mt-1">
                                or click to browse
                            </p>
                        </>
                    )}
                </div>

                {/* Ingestion Logs */}
                <AnimatePresence>
                    {ingestionLogs.length > 0 && (
                        <motion.div
                            initial={{ opacity: 0, height: 0 }}
                            animate={{ opacity: 1, height: 'auto' }}
                            exit={{ opacity: 0, height: 0 }}
                            className="bg-slate-900 border border-border rounded-lg p-4 mb-6 font-mono text-sm max-h-48 overflow-auto"
                        >
                            {ingestionLogs.map((log, i) => (
                                <div key={i} className="text-slate-300">
                                    <span className="text-primary mr-2">➜</span>
                                    {log}
                                </div>
                            ))}
                        </motion.div>
                    )}
                </AnimatePresence>

                {/* Papers List */}
                <div className="space-y-3">
                    <AnimatePresence>
                        {papers.map((paper) => (
                            <motion.div
                                key={paper.id}
                                initial={{ opacity: 0, x: -20 }}
                                animate={{ opacity: 1, x: 0 }}
                                exit={{ opacity: 0, x: 20 }}
                                className="group bg-card border border-border rounded-lg p-4 flex items-center gap-4"
                            >
                                <div className="p-2 bg-muted rounded-lg">
                                    <FileText className="w-5 h-5 text-muted-foreground" />
                                </div>

                                <div className="flex-1 min-w-0">
                                    <div className="font-medium text-foreground truncate">
                                        {paper.title || paper.filename}
                                    </div>
                                    <div className="text-sm text-muted-foreground flex items-center gap-3">
                                        {paper.page_count && <span>{paper.page_count} pages</span>}
                                        <span>{new Date(paper.created_at).toLocaleDateString()}</span>
                                    </div>
                                </div>

                                <div className="flex items-center gap-3">
                                    <div className={cn(
                                        "flex items-center gap-2 px-3 py-1 rounded-full text-sm",
                                        paper.status === 'COMPLETED' && "bg-green-500/10 text-green-500",
                                        paper.status === 'FAILED' && "bg-red-500/10 text-red-500",
                                        paper.status === 'PROCESSING' && "bg-blue-500/10 text-blue-500",
                                        paper.status === 'PENDING' && "bg-muted text-muted-foreground"
                                    )}>
                                        {statusIcon(paper.status)}
                                        {paper.status}
                                    </div>

                                    {paper.status === 'FAILED' && (
                                        <button
                                            onClick={() => retryPaper(paper.id)}
                                            className="p-2 hover:bg-muted rounded-lg text-primary transition-colors"
                                            title="Retry"
                                        >
                                            <RefreshCw className="w-4 h-4" />
                                        </button>
                                    )}

                                    <button
                                        onClick={() => deletePaper(paper.id)}
                                        className="opacity-0 group-hover:opacity-100 p-2 hover:bg-destructive/10 rounded-lg text-destructive transition-all"
                                    >
                                        <Trash2 className="w-4 h-4" />
                                    </button>
                                </div>
                            </motion.div>
                        ))}
                    </AnimatePresence>

                    {papers.length === 0 && (
                        <div className="text-center py-12 text-muted-foreground">
                            <FileText className="w-12 h-12 mx-auto mb-3 opacity-50" />
                            <p>No papers uploaded yet</p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
