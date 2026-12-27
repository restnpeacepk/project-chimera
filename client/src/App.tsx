
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import LandingPage from "./pages/LandingPage";
import ResearchLab from "./pages/ResearchLab";
import ProjectsPage from "./pages/ProjectsPage";
import ProjectDashboard from "./pages/ProjectDashboard";
import ProjectAnalysis from "./pages/ProjectAnalysis";

function App() {
    return (
        <BrowserRouter>
            <Routes>
                <Route element={<Layout />}>
                    <Route path="/" element={<LandingPage />} />
                    <Route path="/lab" element={<ResearchLab />} />
                    <Route path="/projects" element={<ProjectsPage />} />
                    <Route path="/projects/:projectId" element={<ProjectDashboard />} />
                    <Route path="/projects/:projectId/analyze" element={<ProjectAnalysis />} />
                    <Route path="*" element={<Navigate to="/" replace />} />
                </Route>
            </Routes>
        </BrowserRouter>
    );
}

export default App;
