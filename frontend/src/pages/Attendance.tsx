/**
 * Attendance Page
 * Employee attendance logs (aggregated)
 * Columns: Id | Name | Date | Check-In | Check-Out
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
  TableSortLabel,
  TextField,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  CircularProgress,
  Pagination,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { attendanceAPI, employeesAPI } from '../api'
import { formatDate, formatTime } from '../utils/datetime'

export default function Attendance() {
  const [page, setPage] = useState(0)
  const [limit] = useState(100)
  const [employeeCode, setEmployeeCode] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const [orderBy, setOrderBy] = useState<'id' | 'name' | 'date'>('date')
  const [order, setOrder] = useState<'asc' | 'desc'>('desc')

  const { data: employees } = useQuery({
    queryKey: ['employees'],
    queryFn: () => employeesAPI.list({ limit: 1000 }),
  })

  const { data, isLoading, error } = useQuery({
    queryKey: [
      'attendance',
      'employee-logs',
      {
        skip: page * limit,
        limit,
        employee_code: employeeCode || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        order_by: orderBy,
        order,
      },
    ],
    queryFn: () =>
      attendanceAPI.listEmployeeLogs({
        skip: page * limit,
        limit,
        employee_code: employeeCode || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        order_by: orderBy,
        order,
      }),
  })

  const totalPages = data ? Math.ceil(data.total / limit) : 0

  const handleRequestSort = (property: 'id' | 'name' | 'date') => {
    const isAsc = orderBy === property && order === 'asc'
    setOrder(isAsc ? 'desc' : 'asc')
    setOrderBy(property)
    setPage(0)
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Attendance
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Employee daily logs (check-in / check-out)
      </Typography>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          <FormControl sx={{ minWidth: 200 }}>
            <InputLabel>Employee</InputLabel>
            <Select
              value={employeeCode}
              label="Employee"
              onChange={(e) => setEmployeeCode(e.target.value)}
            >
              <MenuItem value="">All Employees</MenuItem>
              {employees?.items.map((emp) => (
                <MenuItem key={emp.id} value={emp.employee_code}>
                  {emp.employee_code} - {(emp.first_name + ' ' + emp.last_name).trim()}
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
          Failed to load attendance logs
        </Typography>
      )}

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell sortDirection={orderBy === 'id' ? order : false}>
                <TableSortLabel
                  active={orderBy === 'id'}
                  direction={orderBy === 'id' ? order : 'asc'}
                  onClick={() => handleRequestSort('id')}
                >
                  Id
                </TableSortLabel>
              </TableCell>
              <TableCell sortDirection={orderBy === 'name' ? order : false}>
                <TableSortLabel
                  active={orderBy === 'name'}
                  direction={orderBy === 'name' ? order : 'asc'}
                  onClick={() => handleRequestSort('name')}
                >
                  Name
                </TableSortLabel>
              </TableCell>
              <TableCell sortDirection={orderBy === 'date' ? order : false}>
                <TableSortLabel
                  active={orderBy === 'date'}
                  direction={orderBy === 'date' ? order : 'desc'}
                  onClick={() => handleRequestSort('date')}
                >
                  Date
                </TableSortLabel>
              </TableCell>
              <TableCell>Check-In</TableCell>
              <TableCell>Check-Out</TableCell>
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
                  No logs found
                </TableCell>
              </TableRow>
            ) : (
              data?.items.map((row) => (
                <TableRow key={`${row.id}-${row.date}`}>
                  <TableCell>{row.id}</TableCell>
                  <TableCell>{row.name}</TableCell>
                  <TableCell>{formatDate(row.date)}</TableCell>
                  <TableCell>{formatTime(row.check_in)}</TableCell>
                  <TableCell>{formatTime(row.check_out)}</TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </TableContainer>

      {totalPages > 1 && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 3 }}>
          <Pagination
            count={totalPages}
            page={page + 1}
            onChange={(_, newPage) => setPage(newPage - 1)}
          />
        </Box>
      )}

      {data && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
          Total: {data.total} transactions
        </Typography>
      )}
    </Box>
  )
}
