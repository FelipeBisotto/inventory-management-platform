import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { Navigate, RouterProvider, createBrowserRouter } from 'react-router-dom';
import Layout from '@/components/Layout';
import { Spinner } from '@/components/ui';
import './styles.css';

// Each page is loaded on demand, so the charting library is only downloaded for the dashboard.
const page = (load: () => Promise<{ default: React.ComponentType }>) => async () => ({
  Component: (await load()).default,
});

const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    hydrateFallbackElement: <Spinner />,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      { path: 'dashboard', lazy: page(() => import('@/pages/DashboardPage')) },
      { path: 'products', lazy: page(() => import('@/pages/ProductsPage')) },
      { path: 'movements', lazy: page(() => import('@/pages/MovementsPage')) },
      { path: 'reports', lazy: page(() => import('@/pages/ReportsPage')) },
      { path: 'assistant', lazy: page(() => import('@/pages/AssistantPage')) },
      { path: '*', element: <Navigate to="/dashboard" replace /> },
    ],
  },
]);

const container = document.getElementById('root');
if (!container) throw new Error('Missing #root element');

createRoot(container).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
);
