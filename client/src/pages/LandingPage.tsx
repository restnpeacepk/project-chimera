
import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { ArrowRight, Sparkles } from "lucide-react";

export default function LandingPage() {
    return (
        <div className="flex flex-col items-center justify-center min-h-full p-8 text-center relative overflow-hidden">

            {/* Background Effects */}
            <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[500px] bg-primary/20 blur-[120px] rounded-full pointer-events-none opacity-50" />

            <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.8, ease: "easeOut" }}
                className="relative z-10 max-w-3xl"
            >
                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/5 border border-white/10 text-sm font-medium text-primary mb-8 backdrop-blur-md">
                    <Sparkles size={14} />
                    <span>Powered by Gemini 3.0 Pro</span>
                </div>

                <h1 className="text-5xl md:text-7xl font-bold tracking-tighter mb-6 bg-gradient-to-b from-white to-white/60 bg-clip-text text-transparent">
                    The AI Principal Investigator
                </h1>

                <p className="text-lg md:text-xl text-muted-foreground mb-10 leading-relaxed max-w-2xl mx-auto">
                    Accelerate your research with a Level 5 reasoning engine.
                    Upload a paper, and watch Chimera extract claims, verify evidence, and build causal graphs in real-time.
                </p>

                <Link
                    to="/projects"
                    className="group inline-flex items-center gap-3 px-8 py-4 rounded-xl bg-primary text-primary-foreground font-semibold text-lg hover:opacity-90 transition-all shadow-xl shadow-primary/20"
                >
                    Enter the Lab
                    <ArrowRight className="group-hover:translate-x-1 transition-transform" />
                </Link>
            </motion.div>
        </div>
    );
}
