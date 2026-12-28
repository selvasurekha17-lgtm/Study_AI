import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { LoadingScreen } from "./components/ui/LoadingScreen";

import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { StudentDashboard } from "./pages/StudentDashboard";
import { SubjectsPage } from "./pages/SubjectsPage";
import { TestGeneratorPage } from "./pages/TestGeneratorPage";
import { ExamInterfacePage } from "./pages/ExamInterfacePage";
import { TestResultsPage } from "./pages/TestResultsPage";
import { PerformancePage } from "./pages/PerformancePage";
import { RecommendationsPage } from "./pages/RecommendationsPage";
import { GamesHubPage } from "./pages/GamesHubPage";
import { GamePlayPage } from "./pages/GamePlayPage";
import { BrainBreakPage } from "./pages/BrainBreakPage";
import { TestHistoryPage } from "./pages/TestHistoryPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ContributePaperPage } from "./pages/ContributePaperPage";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";

const StudentRoute: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingScreen />;
  if (!user) return <Navigate to="/login" replace />;
  // Administrators must use the separate Admin Console, never student exam routes
  if (user.role === "admin") return <Navigate to="/admin" replace />;
  return children;
};

const AdminRoute: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingScreen />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== "admin") return <Navigate to="/dashboard" replace />;
  return children;
};

const AppRoutes: React.FC = () => (
  <Routes>
    {/* Public */}
    <Route path="/" element={<LandingPage />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/register" element={<RegisterPage />} />
    <Route path="/forgot-password" element={<ForgotPasswordPage />} />

    {/* Strictly Student-Only Routes */}
    <Route path="/dashboard" element={<StudentRoute><StudentDashboard /></StudentRoute>} />
    <Route path="/subjects" element={<StudentRoute><SubjectsPage /></StudentRoute>} />
    <Route path="/practice-tests" element={<StudentRoute><TestGeneratorPage /></StudentRoute>} />
    <Route path="/exam/:testId" element={<StudentRoute><ExamInterfacePage /></StudentRoute>} />
    <Route path="/results/:testId" element={<StudentRoute><TestResultsPage /></StudentRoute>} />
    <Route path="/performance" element={<StudentRoute><PerformancePage /></StudentRoute>} />
    <Route path="/recommendations" element={<StudentRoute><RecommendationsPage /></StudentRoute>} />
    <Route path="/games" element={<StudentRoute><GamesHubPage /></StudentRoute>} />
    <Route path="/games/brain-break" element={<StudentRoute><BrainBreakPage /></StudentRoute>} />
    <Route path="/games/play/:subjectId" element={<StudentRoute><GamePlayPage /></StudentRoute>} />
    <Route path="/history" element={<StudentRoute><TestHistoryPage /></StudentRoute>} />
    <Route path="/contribute" element={<StudentRoute><ContributePaperPage /></StudentRoute>} />
    <Route path="/profile" element={<StudentRoute><ProfilePage /></StudentRoute>} />

    {/* Protected Admin Console (Separate Experience) */}
    <Route path="/admin/login" element={<LoginPage />} />
    <Route path="/admin" element={<AdminRoute><AdminDashboardPage /></AdminRoute>} />

    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
);

export const App: React.FC = () => (
  <BrowserRouter>
    <AuthProvider>
      <ToastProvider>
        <AppRoutes />
      </ToastProvider>
    </AuthProvider>
  </BrowserRouter>
);

export default App;
