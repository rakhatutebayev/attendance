/**
 * Dashboard Page
 * Shows system overview and statistics
 */
import { Typography, Grid, Paper, Box, CircularProgress } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { employeesAPI, devicesAPI, documentsAPI } from '../api'
import PeopleIcon from '@mui/icons-material/People'
import DevicesIcon from '@mui/icons-material/Devices'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import PendingIcon from '@mui/icons-material/Pending'

export default function Dashboard() {
  const { data: employees, isLoading: employeesLoading } = useQuery({
    queryKey: ['employees', { status: 'Active', limit: 1000 }],
    queryFn: () => employeesAPI.list({ status: 'Active', limit: 1000 }),
  })

  const { data: devices, isLoading: devicesLoading } = useQuery({
    queryKey: ['devices'],
    queryFn: () => devicesAPI.list(),
  })

  const { data: documents, isLoading: documentsLoading } = useQuery({
    queryKey: ['documents', { status: 'Submitted', limit: 100 }],
    queryFn: () => documentsAPI.list({ status: 'Submitted', limit: 100 }),
  })

  const activeEmployees = employees?.total || 0
  const onlineDevices = devices?.filter((d) => d.is_online).length || 0
  const totalDevices = devices?.length || 0
  const pendingDocuments = documents?.total || 0

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Dashboard
      </Typography>
      <Typography variant="body1" color="text.secondary" sx={{ mb: 3 }}>
        HR Attendance & Timesheet System - United Arab Emirates
      </Typography>

      <Grid container spacing={3}>
        <Grid item xs={12} sm={6} md={3}>
          <Paper sx={{ p: 3, textAlign: 'center' }}>
            {employeesLoading ? (
              <CircularProgress size={40} />
            ) : (
              <>
                <PeopleIcon sx={{ fontSize: 48, color: 'primary.main', mb: 1 }} />
                <Typography variant="h4" gutterBottom>
                  {activeEmployees}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Active Employees
                </Typography>
              </>
            )}
          </Paper>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Paper sx={{ p: 3, textAlign: 'center' }}>
            {devicesLoading ? (
              <CircularProgress size={40} />
            ) : (
              <>
                <DevicesIcon sx={{ fontSize: 48, color: 'success.main', mb: 1 }} />
                <Typography variant="h4" gutterBottom>
                  {onlineDevices}/{totalDevices}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Online Devices
                </Typography>
              </>
            )}
          </Paper>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Paper sx={{ p: 3, textAlign: 'center' }}>
            {documentsLoading ? (
              <CircularProgress size={40} />
            ) : (
              <>
                <PendingIcon sx={{ fontSize: 48, color: 'warning.main', mb: 1 }} />
                <Typography variant="h4" gutterBottom>
                  {pendingDocuments}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Pending Documents
                </Typography>
              </>
            )}
          </Paper>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Paper sx={{ p: 3, textAlign: 'center' }}>
            <CheckCircleIcon sx={{ fontSize: 48, color: 'success.main', mb: 1 }} />
            <Typography variant="h4" gutterBottom>
              System
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Operational
            </Typography>
          </Paper>
        </Grid>
      </Grid>

      <Box sx={{ mt: 4 }}>
        <Typography variant="h6" gutterBottom>
          Recent Activity
        </Typography>
        <Paper sx={{ p: 2 }}>
          <Typography variant="body2" color="text.secondary">
            Dashboard activity and quick actions will appear here.
          </Typography>
        </Paper>
      </Box>
    </Box>
  )
}
