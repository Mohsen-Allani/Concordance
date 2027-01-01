import { Navigate, Route, Routes, useLocation } from 'react-router-dom';

import { useAuth } from './context/AuthContext.jsx';
import AppLayout from './components/layout/AppLayout.jsx';
import { FullPageLoader } from './components/ui/Feedback.jsx';
import ErrorBoundary from './components/ErrorBoundary.jsx';

import LandingPage from './pages/landing/LandingPage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import RegisterPage from './pages/RegisterPage.jsx';
import DashboardPage from './pages/DashboardPage.jsx';
import NewAnalysisPage from './pages/NewAnalysisPage.jsx';
import HistoryPage from './pages/HistoryPage.jsx';
import ReviewQueuePage from './pages/ReviewQueuePage.jsx';
import AnalysisPage from './pages/analysis/AnalysisPage.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';

function RequireAuth({ children }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <FullPageLoader label="Opening your session…" />;
  if (status !== 'authenticated') {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }
  return children;
}

/* Site map:
 *   /            public home page (what the project does)
 *   /login       log in
 *   /register    create an account
 *   /app/...     workspace, for logged-in users only */
export default function App() {
  const location = useLocation();

  return (
    <ErrorBoundary resetKey={location.pathname}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/app"
          element={
            <RequireAuth>
              <AppLayout />
            </RequireAuth>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="analyses" element={<HistoryPage />} />
          <Route path="analyses/new" element={<NewAnalysisPage />} />
          <Route path="analyses/:id" element={<AnalysisPage />} />
          <Route path="reviews" element={<ReviewQueuePage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ErrorBoundary>
  );
}
