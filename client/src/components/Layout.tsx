
import { Outlet, Link } from "react-router-dom";
import { BrainCircuit, LayoutDashboard } from "lucide-react";


export default function Layout() {
    return (
        <div className="flex h-screen bg-background text-foreground font-sans overflow-hidden">
            {/* Sidebar - simplified for SaaS vibe */}
            <aside className="w-64 border-r border-border bg-card/50 backdrop-blur-xl hidden md:flex flex-col">
                <div className="p-6 flex items-center gap-3">
                    <div className="h-10 w-10 bg-primary/20 rounded-xl flex items-center justify-center text-primary">
                        <BrainCircuit size={24} />
                    </div>
                    <h1 className="text-xl font-bold tracking-tight">Chimera</h1>
                </div>

                <nav className="flex-1 px-4 space-y-2 mt-4">
                    <Link
                        to="/projects"
                        className="flex items-center gap-3 px-4 py-3 rounded-lg bg-accent/50 text-accent-foreground font-medium transition-all hover:bg-accent"
                    >
                        <LayoutDashboard size={20} />
                        <span>Projects</span>
                    </Link>
                </nav>

                <div className="p-4 border-t border-border">
                    <div className="bg-gradient-to-br from-primary/10 to-purple-500/10 rounded-lg p-4 border border-white/5">
                        <div className="text-xs font-semibold uppercase text-muted-foreground mb-1">
                            Brain Power
                        </div>
                        <div className="flex items-center gap-2">
                            <span className="h-2 w-2 rounded-full bg-green-500 shadow-[0_0_8px_rgba(34,197,94,0.6)] animate-pulse"></span>
                            <span className="text-sm font-medium">Gemini 3.0: Online</span>
                        </div>
                    </div>
                </div>
            </aside>

            {/* Main Content */}
            <main className="flex-1 flex flex-col relative overflow-auto">
                <Outlet />
            </main>
        </div>
    );
}
