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
import { AdminDashboardPage } from "./pages/AdminDashboardPage";

const ProtectedRoute: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingScreen />;
  if (!user) return <Navigate to="/login" replace />;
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

    {/* Protected Student Routes */}
    <Route path="/dashboard" element={<ProtectedRoute><StudentDashboard /></ProtectedRoute>} />
    <Route path="/subjects" element={<ProtectedRoute><SubjectsPage /></ProtectedRoute>} />
    <Route path="/practice-tests" element={<ProtectedRoute><TestGeneratorPage /></ProtectedRoute>} />
    <Route path="/exam/:testId" element={<ProtectedRoute><ExamInterfacePage /></ProtectedRoute>} />
    <Route path="/results/:testId" element={<ProtectedRoute><TestResultsPage /></ProtectedRoute>} />
    <Route path="/performance" element={<ProtectedRoute><PerformancePage /></ProtectedRoute>} />
    <Route path="/recommendations" element={<ProtectedRoute><RecommendationsPage /></ProtectedRoute>} />
    <Route path="/games" element={<ProtectedRoute><GamesHubPage /></ProtectedRoute>} />
    <Route path="/games/brain-break" element={<ProtectedRoute><BrainBreakPage /></ProtectedRoute>} />
    <Route path="/games/play/:subjectId" element={<ProtectedRoute><GamePlayPage /></ProtectedRoute>} />
    <Route path="/history" element={<ProtectedRoute><TestHistoryPage /></ProtectedRoute>} />
    <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />

    {/* Protected Admin Console */}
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
