/**
 * Device Transactions Page
 * View attendance transactions (immutable raw data) from devices
 * Columns: ID | Name | Date/Time | Status | Device
 */
import { useState } from 'react'
import {
  Typography,
  Box,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  CircularProgress,
  Pagination,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { attendanceAPI, devicesAPI, employeesAPI } from '../api'
import { formatDateTime } from '../utils/datetime'

export default function DeviceTransactions() {
  const [page, setPage] = useState(0)
  const [limit] = useState(100)
  const [employeeCode, setEmployeeCode] = useState('')
  const [deviceSn, setDeviceSn] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const { data: devices } = useQuery({
    queryKey: ['devices'],
    queryFn: () => devicesAPI.list(),
  })

  const { data: employees } = useQuery({
    queryKey: ['employees'],
    queryFn: () => employeesAPI.list({ limit: 1000 }),
  })

  const { data, isLoading, error } = useQuery({
    queryKey: [
      'device-transactions',
      {
        skip: page * limit,
        limit,
        employee_code: employeeCode || undefined,
        device_sn: deviceSn || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      },
    ],
    queryFn: () =>
      attendanceAPI.listTransactions({
        skip: page * limit,
        limit,
        employee_code: employeeCode || undefined,
        device_sn: deviceSn || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      }),
  })

  const totalPages = data ? Math.ceil(data.total / limit) : 0

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Device Transactions
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Raw attendance transactions from biometric devices (immutable)
      </Typography>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          <FormControl sx={{ minWidth: 220 }}>
            <InputLabel>Employee</InputLabel>
            <Select value={employeeCode} label="Employee" onChange={(e) => setEmployeeCode(e.target.value)}>
              <MenuItem value="">All Employees</MenuItem>
              {employees?.items.map((emp) => (
                <MenuItem key={emp.id} value={emp.employee_code}>
                  {emp.employee_code} - {(emp.first_name + ' ' + emp.last_name).trim()}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <FormControl sx={{ minWidth: 220 }}>
            <InputLabel>Device</InputLabel>
            <Select value={deviceSn} label="Device" onChange={(e) => setDeviceSn(e.target.value)}>
              <MenuItem value="">All Devices</MenuItem>
              {devices?.map((dev) => (
                <MenuItem key={dev.id} value={dev.serial_number}>
                  {dev.device_name || dev.serial_number}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <TextField
            label="Start Date"
            type="date"
            InputLabelProps={{ shrink: true }}
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
          <TextField
            label="End Date"
            type="date"
            InputLabelProps={{ shrink: true }}
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </Box>
      </Paper>

      {error && (
        <Typography color="error" sx={{ mb: 2 }}>
          Failed to load device transactions
        </Typography>
      )}

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>ID</TableCell>
              <TableCell>Name</TableCell>
              <TableCell>Date/Time</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Device</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {isLoading ? (
              <TableRow>
                <TableCell colSpan={5} align="center">
                  <CircularProgress />
                </TableCell>
              </TableRow>
            ) : data?.items.length === 0 ? (
              <TableRow>
                <TableCell colSpan={5} align="center">
                  No transactions found
                </TableCell>
              </TableRow>
            ) : (
              data?.items.map((txn) => (
                <TableRow key={txn.id}>
                  <TableCell>{txn.id}</TableCell>
                  <TableCell>{txn.name || txn.employee_code}</TableCell>
                  <TableCell>{formatDateTime(txn.punch_time)}</TableCell>
                  <TableCell>{txn.status ?? '-'}</TableCell>
                  <TableCell>{txn.device || txn.device_sn}</TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </TableContainer>

      {totalPages > 1 && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 3 }}>
          <Pagination count={totalPages} page={page + 1} onChange={(_, newPage) => setPage(newPage - 1)} />
        </Box>
      )}
    </Box>
  )
}

