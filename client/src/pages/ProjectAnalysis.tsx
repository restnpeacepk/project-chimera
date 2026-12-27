/**
 * ProjectAnalysis - Cross-paper analysis: claims, contradictions, gaps
 */

import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
    ArrowLeft,
    Loader2,
    AlertTriangle,
    Lightbulb,
    FileText,
    Search,
    Zap
} from 'lucide-react';
import { cn } from '../lib/utils';

interface Claim {
    id: string;
    paper_id: string;
    claim_text: string;
    claim_type: string | null;
    confidence: number | null;
    paper_title: string | null;
}

interface Contradiction {
    claim_a_text: string;
    claim_b_text: string;
    paper_a_title: string | null;
    paper_b_title: string | null;
    contradiction_type: string;
    similarity_score: number;
    explanation: string;
}

interface ResearchGap {
    description: string;
    related_claims: string[];
    suggested_hypothesis: string;
    priority: string;
}

interface AnalysisResult {
    total_papers: number;
    total_claims: number;
    contradictions: Contradiction[];
    research_gaps: ResearchGap[];
}

const API_BASE = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000';

export default function ProjectAnalysis() {
    const { projectId } = useParams<{ projectId: string }>();
    const [claims, setClaims] = useState<Claim[]>([]);
    const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
    const [loading, setLoading] = useState(true);
    const [analyzing, setAnalyzing] = useState(false);
    const [activeTab, setActiveTab] = useState<'claims' | 'contradictions' | 'gaps'>('claims');
    const [searchQuery, setSearchQuery] = useState('');
    const [filterPaper, setFilterPaper] = useState<string | null>(null);

    useEffect(() => {
        if (projectId) {
            fetchClaims();
        }
    }, [projectId]);

    const fetchClaims = async () => {
        try {
            const response = await fetch(`${API_BASE}/api/projects/${projectId}/claims`);
            const data = await response.json();
            setClaims(data);
        } catch (error) {
            console.error('Failed to fetch claims:', error);
        } finally {
            setLoading(false);
        }
    };

    const runAnalysis = async () => {
        setAnalyzing(true);
        try {
            const response = await fetch(`${API_BASE}/api/projects/${projectId}/analyze`, {
                method: 'POST'
            });
            const data = await response.json();
            setAnalysis(data);
            setActiveTab('contradictions');
        } catch (error) {
            console.error('Analysis failed:', error);
        } finally {
            setAnalyzing(false);
        }
    };

    const filteredClaims = claims.filter(c => {
        const matchesSearch = c.claim_text.toLowerCase().includes(searchQuery.toLowerCase());
        const matchesPaper = !filterPaper || c.paper_title === filterPaper;
        return matchesSearch && matchesPaper;
    });

    const uniquePapers = [...new Set(claims.map(c => c.paper_title).filter(Boolean))];

    const priorityColors = {
        HIGH: 'bg-red-500/10 text-red-500 border-red-500/20',
        MEDIUM: 'bg-yellow-500/10 text-yellow-500 border-yellow-500/20',
        LOW: 'bg-green-500/10 text-green-500 border-green-500/20'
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
                    <Link to={`/projects/${projectId}`} className="p-2 hover:bg-muted rounded-lg transition-colors">
                        <ArrowLeft className="w-5 h-5 text-muted-foreground" />
                    </Link>
                    <div className="flex-1">
                        <h1 className="text-2xl font-bold text-foreground">Cross-Paper Analysis</h1>
                        <p className="text-muted-foreground">
                            {claims.length} claims from {uniquePapers.length} papers
                        </p>
                    </div>
                    <motion.button
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                        onClick={runAnalysis}
                        disabled={analyzing || claims.length < 2}
                        className={cn(
                            "flex items-center gap-2 px-4 py-2 rounded-lg font-medium",
                            analyzing || claims.length < 2
                                ? "bg-muted text-muted-foreground"
                                : "bg-primary text-primary-foreground shadow-lg shadow-primary/20"
                        )}
                    >
                        {analyzing ? (
                            <Loader2 className="w-5 h-5 animate-spin" />
                        ) : (
                            <Zap className="w-5 h-5" />
                        )}
                        {analyzing ? 'Analyzing...' : 'Run Analysis'}
                    </motion.button>
                </div>

                {/* Tabs */}
                <div className="flex gap-2 mb-6 border-b border-border">
                    <button
                        onClick={() => setActiveTab('claims')}
                        className={cn(
                            "px-4 py-2 font-medium transition-colors border-b-2 -mb-px",
                            activeTab === 'claims'
                                ? "border-primary text-primary"
                                : "border-transparent text-muted-foreground hover:text-foreground"
                        )}
                    >
                        <FileText className="w-4 h-4 inline mr-2" />
                        Claims ({claims.length})
                    </button>
                    <button
                        onClick={() => setActiveTab('contradictions')}
                        className={cn(
                            "px-4 py-2 font-medium transition-colors border-b-2 -mb-px",
                            activeTab === 'contradictions'
                                ? "border-primary text-primary"
                                : "border-transparent text-muted-foreground hover:text-foreground"
                        )}
                    >
                        <AlertTriangle className="w-4 h-4 inline mr-2" />
                        Contradictions ({analysis?.contradictions.length || 0})
                    </button>
                    <button
                        onClick={() => setActiveTab('gaps')}
                        className={cn(
                            "px-4 py-2 font-medium transition-colors border-b-2 -mb-px",
                            activeTab === 'gaps'
                                ? "border-primary text-primary"
                                : "border-transparent text-muted-foreground hover:text-foreground"
                        )}
                    >
                        <Lightbulb className="w-4 h-4 inline mr-2" />
                        Research Gaps ({analysis?.research_gaps.length || 0})
                    </button>
                </div>

                {/* Claims Tab */}
                {activeTab === 'claims' && (
                    <div>
                        {/* Filters */}
                        <div className="flex gap-4 mb-4">
                            <div className="flex-1 relative">
                                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                                <input
                                    type="text"
                                    placeholder="Search claims..."
                                    value={searchQuery}
                                    onChange={(e) => setSearchQuery(e.target.value)}
                                    className="w-full pl-10 pr-4 py-2 bg-card border border-border rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/50"
                                />
                            </div>
                            <select
                                value={filterPaper ?? ''}
                                onChange={(e) => setFilterPaper(e.target.value || null)}
                                className="px-4 py-2 bg-card border border-border rounded-lg text-foreground"
                            >
                                <option value="">All Papers</option>
                                {uniquePapers.map(paper => (
                                    <option key={paper} value={paper || ''}>{paper}</option>
                                ))}
                            </select>
                        </div>

                        {/* Claims List */}
                        <div className="space-y-3">
                            {filteredClaims.map((claim) => (
                                <motion.div
                                    key={claim.id}
                                    initial={{ opacity: 0 }}
                                    animate={{ opacity: 1 }}
                                    className="bg-card border border-border rounded-lg p-4"
                                >
                                    <p className="text-foreground">{claim.claim_text}</p>
                                    <div className="flex items-center gap-3 mt-2 text-sm text-muted-foreground">
                                        <span className="px-2 py-0.5 bg-muted rounded">
                                            {claim.paper_title}
                                        </span>
                                        {claim.claim_type && (
                                            <span className="px-2 py-0.5 bg-primary/10 text-primary rounded">
                                                {claim.claim_type}
                                            </span>
                                        )}
                                    </div>
                                </motion.div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Contradictions Tab */}
                {activeTab === 'contradictions' && (
                    <div>
                        {!analysis?.contradictions.length ? (
                            <div className="text-center py-12">
                                <AlertTriangle className="w-12 h-12 mx-auto text-muted-foreground/50 mb-3" />
                                <p className="text-muted-foreground">
                                    {analysis ? 'No contradictions found' : 'Run analysis to detect contradictions'}
                                </p>
                            </div>
                        ) : (
                            <div className="space-y-4">
                                {analysis.contradictions.map((c, i) => (
                                    <motion.div
                                        key={i}
                                        initial={{ opacity: 0, y: 20 }}
                                        animate={{ opacity: 1, y: 0 }}
                                        className="bg-card border border-red-500/20 rounded-xl p-5"
                                    >
                                        <div className="flex items-center gap-2 mb-4">
                                            <AlertTriangle className="w-5 h-5 text-red-500" />
                                            <span className="font-semibold text-red-500">
                                                {c.contradiction_type} Contradiction
                                            </span>
                                            <span className="ml-auto text-sm text-muted-foreground">
                                                {Math.round(c.similarity_score * 100)}% similarity
                                            </span>
                                        </div>

                                        <div className="grid grid-cols-2 gap-4">
                                            <div className="p-3 bg-muted/50 rounded-lg">
                                                <div className="text-xs text-muted-foreground mb-1">
                                                    {c.paper_a_title}
                                                </div>
                                                <p className="text-foreground text-sm">{c.claim_a_text}</p>
                                            </div>
                                            <div className="p-3 bg-muted/50 rounded-lg">
                                                <div className="text-xs text-muted-foreground mb-1">
                                                    {c.paper_b_title}
                                                </div>
                                                <p className="text-foreground text-sm">{c.claim_b_text}</p>
                                            </div>
                                        </div>

                                        <div className="mt-4 p-3 bg-red-500/5 border border-red-500/20 rounded-lg">
                                            <p className="text-sm text-foreground">{c.explanation}</p>
                                        </div>
                                    </motion.div>
                                ))}
                            </div>
                        )}
                    </div>
                )}

                {/* Research Gaps Tab */}
                {activeTab === 'gaps' && (
                    <div>
                        {!analysis?.research_gaps.length ? (
                            <div className="text-center py-12">
                                <Lightbulb className="w-12 h-12 mx-auto text-muted-foreground/50 mb-3" />
                                <p className="text-muted-foreground">
                                    {analysis ? 'No research gaps identified' : 'Run analysis to identify gaps'}
                                </p>
                            </div>
                        ) : (
                            <div className="space-y-4">
                                {analysis.research_gaps.map((gap, i) => (
                                    <motion.div
                                        key={i}
                                        initial={{ opacity: 0, y: 20 }}
                                        animate={{ opacity: 1, y: 0 }}
                                        className={cn(
                                            "border rounded-xl p-5",
                                            priorityColors[gap.priority as keyof typeof priorityColors] || priorityColors.MEDIUM
                                        )}
                                    >
                                        <div className="flex items-center gap-2 mb-3">
                                            <Lightbulb className="w-5 h-5" />
                                            <span className="font-semibold">{gap.priority} Priority Gap</span>
                                        </div>

                                        <p className="text-foreground mb-4">{gap.description}</p>

                                        <div className="p-3 bg-background/50 rounded-lg mb-3">
                                            <div className="text-xs text-muted-foreground mb-1">Suggested Hypothesis</div>
                                            <p className="text-foreground font-medium">{gap.suggested_hypothesis}</p>
                                        </div>

                                        {gap.related_claims.length > 0 && (
                                            <div className="text-xs text-muted-foreground">
                                                Related to {gap.related_claims.length} claims
                                            </div>
                                        )}
                                    </motion.div>
                                ))}
                            </div>
                        )}
                    </div>
                )}
            </div>
        </div>
    );
}
