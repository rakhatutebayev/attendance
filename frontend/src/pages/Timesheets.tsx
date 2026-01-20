/**
 * Timesheets Page
 * View and export timesheets (UAE format)
 */
import { useState } from 'react'
import {
  endOfMonth,
  endOfWeek,
  format as formatDateFns,
  startOfMonth,
  startOfWeek,
  subMonths,
  subWeeks,
} from 'date-fns'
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
  TextField,
  MenuItem,
  FormControl,
  InputLabel,
  OutlinedInput,
  Select,
  Checkbox,
  ListItemText,
  Chip,
  Alert,
  CircularProgress,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { timesheetsAPI, employeesAPI } from '../api'
import DownloadIcon from '@mui/icons-material/Download'
import CalculateIcon from '@mui/icons-material/Calculate'
import { formatDate, formatTime } from '../utils/datetime'

type PeriodPreset = 'this_month' | 'last_month' | 'this_week' | 'last_week' | 'custom'

export default function Timesheets() {
  const [selectedEmployees, setSelectedEmployees] = useState<number[]>([])
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [periodPreset, setPeriodPreset] = useState<PeriodPreset>('custom')
  const [period, setPeriod] = useState('')
  const [exportFormat, setExportFormat] = useState<'csv' | 'excel'>('csv')
  const [openExportDialog, setOpenExportDialog] = useState(false)

  const { data: employees } = useQuery({
    queryKey: ['employees'],
    queryFn: () => employeesAPI.list({ limit: 1000 }),
  })

  const employeesById = (employees?.items || []).reduce<Record<number, { label: string }>>((acc, e) => {
    acc[e.id] = { label: `${e.employee_code} - ${(e.first_name + ' ' + e.last_name).trim()}` }
    return acc
  }, {})

  const selectedEmployeeForCalc = selectedEmployees.length === 1 ? selectedEmployees[0] : ''
  const employeeIdsCsv = selectedEmployees.length ? selectedEmployees.join(',') : undefined

  const { data: dailyTimesheets, isLoading: dailyLoading } = useQuery({
    queryKey: ['timesheets', 'daily', { employee_ids: employeeIdsCsv, start_date: startDate, end_date: endDate }],
    queryFn: () =>
      timesheetsAPI.getDaily({
        employee_ids: employeeIdsCsv,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      }),
    enabled: !!(startDate && endDate),
  })

  const { data: monthlyTimesheets, isLoading: monthlyLoading } = useQuery({
    queryKey: ['timesheets', 'monthly', { employee_id: selectedEmployeeForCalc }],
    queryFn: () =>
      timesheetsAPI.getMonthly({
        employee_id: (selectedEmployeeForCalc as number) || undefined,
      }),
    enabled: selectedEmployees.length === 1,
  })

  const handleExport = async () => {
    if (!period) return
    try {
      const result = await timesheetsAPI.exportPayroll(period, exportFormat)
      // In a real app, download the file
      alert(`Export completed: ${result.filename}`)
      setOpenExportDialog(false)
    } catch (error) {
      alert('Export failed')
    }
  }

  const applyPreset = (preset: PeriodPreset) => {
    const today = new Date()
    const weekStartsOn = 1 // Monday

    if (preset === 'custom') {
      setPeriodPreset('custom')
      return
    }

    let start: Date
    let end: Date

    if (preset === 'this_month') {
      start = startOfMonth(today)
      end = endOfMonth(today)
    } else if (preset === 'last_month') {
      const d = subMonths(today, 1)
      start = startOfMonth(d)
      end = endOfMonth(d)
    } else if (preset === 'this_week') {
      start = startOfWeek(today, { weekStartsOn })
      end = endOfWeek(today, { weekStartsOn })
    } else {
      const d = subWeeks(today, 1)
      start = startOfWeek(d, { weekStartsOn })
      end = endOfWeek(d, { weekStartsOn })
    }

    setPeriodPreset(preset)
    setStartDate(formatDateFns(start, 'yyyy-MM-dd'))
    setEndDate(formatDateFns(end, 'yyyy-MM-dd'))
  }

  const setExportPreset = (preset: 'this_month' | 'last_month') => {
    const today = new Date()
    const d = preset === 'last_month' ? subMonths(today, 1) : today
    setPeriod(formatDateFns(d, 'yyyy-MM'))
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
        <Typography variant="h4">Timesheets</Typography>
        <Button
          variant="contained"
          startIcon={<DownloadIcon />}
          onClick={() => setOpenExportDialog(true)}
        >
          Export Payroll
        </Button>
      </Box>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          <FormControl sx={{ minWidth: 220 }} variant="outlined">
            <InputLabel>Period</InputLabel>
            <Select
              variant="outlined"
              value={periodPreset}
              label="Period"
              onChange={(e) => applyPreset(e.target.value as PeriodPreset)}
            >
              <MenuItem value="this_month">This Month</MenuItem>
              <MenuItem value="last_month">Last Month</MenuItem>
              <MenuItem value="this_week">This Week</MenuItem>
              <MenuItem value="last_week">Last Week</MenuItem>
              <MenuItem value="custom">Custom</MenuItem>
            </Select>
          </FormControl>
          <FormControl sx={{ minWidth: 200 }} variant="outlined">
            <InputLabel id="employees-label" shrink>
              Employees
            </InputLabel>
            <Select
              multiple
              value={selectedEmployees}
              id="employees-select"
              labelId="employees-label"
              label="Employees"
              input={<OutlinedInput label="Employees" notched />}
              renderValue={(selected) => {
                const sel = selected as number[]
                if (!sel.length) return ''
                if (sel.length === 1) return employeesById[sel[0]]?.label || `Employee #${sel[0]}`
                return `${sel.length} employees selected`
              }}
              onChange={(e) => {
                const v = e.target.value as unknown as number[] | string[]
                const ids = (v as any[]).map((x) => Number(x)).filter((n) => Number.isFinite(n))
                setSelectedEmployees(ids)
              }}
            >
              {employees?.items.map((emp) => (
                <MenuItem key={emp.id} value={emp.id}>
                  <Checkbox checked={selectedEmployees.indexOf(emp.id) > -1} />
                  <ListItemText primary={`${emp.employee_code} - ${(emp.first_name + ' ' + emp.last_name).trim()}`} />
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <TextField
            label="Start Date"
            type="date"
            InputLabelProps={{ shrink: true }}
            value={startDate}
            onChange={(e) => {
              setPeriodPreset('custom')
              setStartDate(e.target.value)
            }}
          />
          <TextField
            label="End Date"
            type="date"
            InputLabelProps={{ shrink: true }}
            value={endDate}
            onChange={(e) => {
              setPeriodPreset('custom')
              setEndDate(e.target.value)
            }}
          />
          <Button
            variant="outlined"
            startIcon={<CalculateIcon />}
            onClick={async () => {
              if (selectedEmployeeForCalc && startDate && endDate) {
                await timesheetsAPI.calculate(selectedEmployeeForCalc as number, startDate, endDate)
              }
            }}
            disabled={selectedEmployees.length !== 1 || !startDate || !endDate}
          >
            Calculate
          </Button>
        </Box>
      </Paper>

      {startDate && endDate && (
        <Box sx={{ mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Daily Timesheets
          </Typography>
          <TableContainer component={Paper}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Employee</TableCell>
                  <TableCell>Date</TableCell>
                  <TableCell>Check-In</TableCell>
                  <TableCell>Check-Out</TableCell>
                  <TableCell>Worked Hours</TableCell>
                  <TableCell>Normal Hours</TableCell>
                  <TableCell>OT Regular</TableCell>
                  <TableCell>OT Night</TableCell>
                  <TableCell>OT Weekend</TableCell>
                  <TableCell>Late (min)</TableCell>
                  <TableCell>Status</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {dailyLoading ? (
                  <TableRow>
                    <TableCell colSpan={11} align="center">
                      <CircularProgress />
                    </TableCell>
                  </TableRow>
                ) : dailyTimesheets?.items.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={11} align="center">
                      No timesheets found
                    </TableCell>
                  </TableRow>
                ) : (
                  dailyTimesheets?.items.map((ts) => (
                    <TableRow key={ts.id}>
                      <TableCell>{employeesById[ts.employee_id]?.label || ts.employee_id}</TableCell>
                      <TableCell>{formatDate(ts.date)}</TableCell>
                      <TableCell>{formatTime(ts.actual_check_in)}</TableCell>
                      <TableCell>{formatTime(ts.actual_check_out)}</TableCell>
                      <TableCell>{ts.worked_hours?.toFixed(2) || '-'}</TableCell>
                      <TableCell>{ts.normal_hours?.toFixed(2) || '-'}</TableCell>
                      <TableCell>{ts.ot_regular_hours?.toFixed(2) || '-'}</TableCell>
                      <TableCell>{ts.ot_night_hours?.toFixed(2) || '-'}</TableCell>
                      <TableCell>{ts.ot_weekend_hours?.toFixed(2) || '-'}</TableCell>
                      <TableCell>{ts.late_minutes || 0}</TableCell>
                      <TableCell>
                        <Chip label={ts.status} size="small" />
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </TableContainer>
        </Box>
      )}

      {selectedEmployees.length === 1 && (
        <Box>
          <Typography variant="h6" gutterBottom>
            Monthly Summary
          </Typography>
          <TableContainer component={Paper}>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell>Period</TableCell>
                  <TableCell>Working Days</TableCell>
                  <TableCell>Present Days</TableCell>
                  <TableCell>Paid Leave</TableCell>
                  <TableCell>Sick Days</TableCell>
                  <TableCell>Unpaid Days</TableCell>
                  <TableCell>Normal Hours</TableCell>
                  <TableCell>OT Regular</TableCell>
                  <TableCell>OT Night</TableCell>
                  <TableCell>OT Weekend</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {monthlyLoading ? (
                  <TableRow>
                    <TableCell colSpan={10} align="center">
                      <CircularProgress />
                    </TableCell>
                  </TableRow>
                ) : monthlyTimesheets?.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={10} align="center">
                      No monthly timesheets found
                    </TableCell>
                  </TableRow>
                ) : (
                  monthlyTimesheets?.map((ts) => (
                    <TableRow key={ts.id}>
                      <TableCell>
                        {ts.year}-{String(ts.month).padStart(2, '0')}
                      </TableCell>
                      <TableCell>{ts.working_days}</TableCell>
                      <TableCell>{ts.present_days}</TableCell>
                      <TableCell>{ts.paid_leave_days.toFixed(2)}</TableCell>
                      <TableCell>{ts.sick_days.toFixed(2)}</TableCell>
                      <TableCell>{ts.unpaid_days.toFixed(2)}</TableCell>
                      <TableCell>{ts.total_normal_hours.toFixed(2)}</TableCell>
                      <TableCell>{ts.total_ot_regular_hours.toFixed(2)}</TableCell>
                      <TableCell>{ts.total_ot_night_hours.toFixed(2)}</TableCell>
                      <TableCell>{ts.total_ot_weekend_hours.toFixed(2)}</TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </TableContainer>
        </Box>
      )}

      {/* Export Dialog */}
      <Dialog open={openExportDialog} onClose={() => setOpenExportDialog(false)}>
        <DialogTitle>Export Payroll</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: 2, minWidth: 300 }}>
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
              <Button size="small" variant="outlined" onClick={() => setExportPreset('this_month')}>
                This Month
              </Button>
              <Button size="small" variant="outlined" onClick={() => setExportPreset('last_month')}>
                Last Month
              </Button>
            </Box>
            <TextField
              label="Period (YYYY-MM)"
              type="month"
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              helperText="Format: YYYY-MM"
            />
            <FormControl fullWidth>
              <InputLabel>Format</InputLabel>
              <Select
                value={exportFormat}
                label="Format"
                onChange={(e) => setExportFormat(e.target.value as 'csv' | 'excel')}
              >
                <MenuItem value="csv">CSV</MenuItem>
                <MenuItem value="excel">Excel</MenuItem>
              </Select>
            </FormControl>
            <Alert severity="info">
              Only approved documents are included in payroll export.
            </Alert>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenExportDialog(false)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={handleExport}
            disabled={!period || !period.match(/^\d{4}-\d{2}$/)}
          >
            Export
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
