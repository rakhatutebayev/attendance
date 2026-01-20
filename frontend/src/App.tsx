import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Container } from '@mui/material'
import Dashboard from './pages/Dashboard'
import Login from './pages/Login'
import Employees from './pages/Employees'
import Devices from './pages/Devices'
import Attendance from './pages/Attendance'
import DeviceTransactions from './pages/DeviceTransactions'
import Documents from './pages/Documents'
import Timesheets from './pages/Timesheets'
import OrganizationPositions from './pages/OrganizationPositions'
import Rules from './pages/Rules'
import Layout from './components/Layout'
import ProtectedRoute from './components/ProtectedRoute'

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <Dashboard />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/employees"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <Employees />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/devices"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <Devices />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/device-transactions"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <DeviceTransactions />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/attendance"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <Attendance />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/documents"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <Documents />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/timesheets"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <Timesheets />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/organization/positions"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <OrganizationPositions />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route
        path="/rules"
        element={
          <ProtectedRoute>
            <Layout>
              <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
                <Rules />
              </Container>
            </Layout>
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  )
}

export default App
