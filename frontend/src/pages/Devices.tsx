/**
 * Devices Page
 * List and manage ZKTeco devices
 */
import { useState } from 'react'
import {
  Typography,
  Button,
  Box,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Chip,
  IconButton,
  Alert,
  CircularProgress,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
} from '@mui/material'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { devicesAPI, Device, DeviceCreate } from '../api'
import AddIcon from '@mui/icons-material/Add'
import SyncIcon from '@mui/icons-material/Sync'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import ErrorIcon from '@mui/icons-material/Error'
import RefreshIcon from '@mui/icons-material/Refresh'
import EditIcon from '@mui/icons-material/Edit'
import WifiTetheringIcon from '@mui/icons-material/WifiTethering'
import { formatDateTime } from '../utils/datetime'

export default function Devices() {
  const [openDialog, setOpenDialog] = useState(false)
  const [selectedDevice, setSelectedDevice] = useState<Device | null>(null)
  const [formData, setFormData] = useState<Partial<DeviceCreate>>({
    serial_number: '',
    device_name: '',
    ip_address: '',
    port: 4370,
    location: '',
    timezone: 'Asia/Dubai',
    connection_mode: 'PULL',
    password: '',
  })

  const queryClient = useQueryClient()

  const { data: devices, isLoading, error, refetch } = useQuery({
    queryKey: ['devices'],
    queryFn: () => devicesAPI.list(),
  })

  const createMutation = useMutation({
    mutationFn: (data: DeviceCreate) => devicesAPI.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
      setOpenDialog(false)
      setSelectedDevice(null)
      resetForm()
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<DeviceCreate> }) =>
      devicesAPI.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
      setOpenDialog(false)
      setSelectedDevice(null)
      resetForm()
    },
  })

  const syncMutation = useMutation({
    mutationFn: (id: number) => devicesAPI.sync(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
      setTimeout(() => refetch(), 2000) // Refresh after 2 seconds
    },
  })

  const syncEmployeesMutation = useMutation({
    mutationFn: (id: number) => devicesAPI.syncEmployees(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
    },
  })

  const checkMutation = useMutation({
    mutationFn: (id: number) => devicesAPI.check(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
    },
  })

  const resetForm = () => {
    setFormData({
      serial_number: '',
      device_name: '',
      ip_address: '',
      port: 4370,
      location: '',
      timezone: 'Asia/Dubai',
      connection_mode: 'PULL',
      password: '',
    })
  }

  const handleOpenCreate = () => {
    setSelectedDevice(null)
    resetForm()
    setOpenDialog(true)
  }

  const handleOpenEdit = (device: Device) => {
    setSelectedDevice(device)
    setFormData({
      serial_number: device.serial_number,
      device_name: device.device_name || '',
      ip_address: device.ip_address,
      port: device.port,
      location: device.location || '',
      timezone: device.timezone || 'Asia/Dubai',
      connection_mode: device.connection_mode || 'PULL',
      // password is not returned by API; leave empty unless user wants to update it
      password: '',
    })
    setOpenDialog(true)
  }

  const handleSubmit = () => {
    if (selectedDevice) {
      // do not send serial_number in update
      const { serial_number, ...updateData } = formData
      updateMutation.mutate({ id: selectedDevice.id, data: updateData })
    } else {
      createMutation.mutate(formData as DeviceCreate)
    }
  }

  const handleSync = (id: number) => {
    syncMutation.mutate(id)
  }

  const handleSyncEmployees = (id: number) => {
    syncEmployeesMutation.mutate(id)
  }

  const getStatus = (device: Device) => {
    if (!device.last_seen && !device.is_online) return { label: 'Unknown', color: 'default' as const }
    if (device.is_online) return { label: 'Online', color: 'success' as const }
    return { label: 'Offline', color: 'error' as const }
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
        <Typography variant="h4">Devices</Typography>
        <Box sx={{ display: 'flex', gap: 2 }}>
          <Button
            variant="outlined"
            startIcon={<RefreshIcon />}
            onClick={() => refetch()}
          >
            Refresh
          </Button>
          <Button
            variant="contained"
            startIcon={<AddIcon />}
            onClick={handleOpenCreate}
          >
            Add Device
          </Button>
        </Box>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          Failed to load devices
        </Alert>
      )}

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Serial Number</TableCell>
              <TableCell>Name</TableCell>
              <TableCell>IP Address</TableCell>
              <TableCell>Location</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Last Sync</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {isLoading ? (
              <TableRow>
                <TableCell colSpan={7} align="center">
                  <CircularProgress />
                </TableCell>
              </TableRow>
            ) : devices?.length === 0 ? (
              <TableRow>
                <TableCell colSpan={7} align="center">
                  No devices found. Add a device to get started.
                </TableCell>
              </TableRow>
            ) : (
              devices?.map((device) => (
                <TableRow key={device.id}>
                  <TableCell>{device.serial_number}</TableCell>
                  <TableCell>{device.device_name || '-'}</TableCell>
                  <TableCell>{device.ip_address}:{device.port}</TableCell>
                  <TableCell>{device.location || '-'}</TableCell>
                  <TableCell>
                    {(() => {
                      const st = getStatus(device)
                      return (
                    <Chip
                      icon={st.label === 'Online' ? <CheckCircleIcon /> : st.label === 'Offline' ? <ErrorIcon /> : undefined}
                      label={st.label}
                      color={st.color}
                      size="small"
                    />
                      )
                    })()}
                  </TableCell>
                  <TableCell>
                    {device.last_sync
                      ? formatDateTime(device.last_sync)
                      : 'Never'}
                  </TableCell>
                  <TableCell>
                    <Box sx={{ display: 'flex', gap: 1 }}>
                      <IconButton
                        size="small"
                        onClick={() => handleOpenEdit(device)}
                        title="Edit device"
                      >
                        <EditIcon />
                      </IconButton>
                      <Button
                        size="small"
                        variant="outlined"
                        startIcon={<WifiTetheringIcon />}
                        onClick={() => checkMutation.mutate(device.id)}
                        disabled={checkMutation.isPending}
                      >
                        Check
                      </Button>
                      <Button
                        size="small"
                        variant="outlined"
                        startIcon={<SyncIcon />}
                        onClick={() => handleSync(device.id)}
                        disabled={syncMutation.isPending}
                      >
                        Sync
                      </Button>
                      <Button
                        size="small"
                        variant="outlined"
                        onClick={() => handleSyncEmployees(device.id)}
                        disabled={syncEmployeesMutation.isPending}
                      >
                        Sync Employees
                      </Button>
                    </Box>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </TableContainer>

      <Dialog open={openDialog} onClose={() => setOpenDialog(false)} maxWidth="sm" fullWidth>
        <DialogTitle>{selectedDevice ? 'Edit Device' : 'Add Device'}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: 2 }}>
            <TextField
              label="Serial Number"
              required
              fullWidth
              value={formData.serial_number}
              onChange={(e) => setFormData({ ...formData, serial_number: e.target.value })}
              disabled={!!selectedDevice}
            />
            <TextField
              label="Device Name"
              fullWidth
              value={formData.device_name}
              onChange={(e) => setFormData({ ...formData, device_name: e.target.value })}
            />
            <TextField
              label="IP Address"
              required
              fullWidth
              value={formData.ip_address}
              onChange={(e) => setFormData({ ...formData, ip_address: e.target.value })}
            />
            <TextField
              label="Port"
              type="number"
              fullWidth
              value={formData.port}
              onChange={(e) => setFormData({ ...formData, port: parseInt(e.target.value) || 4370 })}
            />
            <TextField
              label="Location"
              fullWidth
              value={formData.location}
              onChange={(e) => setFormData({ ...formData, location: e.target.value })}
            />
            <TextField
              label="Timezone"
              fullWidth
              value={formData.timezone}
              onChange={(e) => setFormData({ ...formData, timezone: e.target.value })}
            />
            <TextField
              label="Connection Mode"
              select
              fullWidth
              value={formData.connection_mode || 'PULL'}
              onChange={(e) => setFormData({ ...formData, connection_mode: e.target.value })}
            >
              <option value="PULL">PULL</option>
              <option value="PUSH">PUSH</option>
            </TextField>
            <TextField
              label="Device Password (optional)"
              fullWidth
              type="password"
              value={formData.password}
              onChange={(e) => setFormData({ ...formData, password: e.target.value })}
              helperText="Leave empty to keep unchanged"
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={handleSubmit}
            disabled={
              (!selectedDevice && (!formData.serial_number || !formData.ip_address)) ||
              (selectedDevice && !formData.ip_address) ||
              createMutation.isPending ||
              updateMutation.isPending
            }
          >
            {createMutation.isPending || updateMutation.isPending ? (
              <CircularProgress size={24} />
            ) : selectedDevice ? (
              'Save'
            ) : (
              'Create'
            )}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
