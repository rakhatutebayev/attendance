/**
 * Employees Page
 * List, create, and manage employees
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
  IconButton,
  Chip,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Alert,
  CircularProgress,
  Pagination,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
} from '@mui/material'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { employeesAPI, Employee, EmployeeCreate, positionsAPI, Position } from '../api'
import AddIcon from '@mui/icons-material/Add'
import EditIcon from '@mui/icons-material/Edit'
import PersonIcon from '@mui/icons-material/Person'

export default function Employees() {
  const [page, setPage] = useState(0)
  const [limit] = useState(50)
  const [openDialog, setOpenDialog] = useState(false)
  const [selectedEmployee, setSelectedEmployee] = useState<Employee | null>(null)
  const [formData, setFormData] = useState<Partial<EmployeeCreate>>({
    employee_code: '',
    first_name: '',
    last_name: '',
    department: '',
    lunch_break_hours: 1,
    status: 'Active',
  })

  const queryClient = useQueryClient()

  const { data: positions } = useQuery({
    queryKey: ['positions', { include_inactive: false }],
    queryFn: () => positionsAPI.list(),
  })

  const { data, isLoading, error } = useQuery({
    queryKey: ['employees', { skip: page * limit, limit }],
    queryFn: () => employeesAPI.list({ skip: page * limit, limit }),
  })

  const createMutation = useMutation({
    mutationFn: (data: EmployeeCreate) => employeesAPI.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['employees'] })
      setOpenDialog(false)
      resetForm()
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<EmployeeCreate> }) =>
      employeesAPI.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['employees'] })
      setOpenDialog(false)
      setSelectedEmployee(null)
      resetForm()
    },
  })

  const resetForm = () => {
    setFormData({
      employee_code: '',
      first_name: '',
      last_name: '',
      department: '',
      position_id: null,
      lunch_break_hours: 1,
      status: 'Active',
    })
  }

  const handleOpenCreate = () => {
    setSelectedEmployee(null)
    resetForm()
    setOpenDialog(true)
  }

  const handleOpenEdit = (employee: Employee) => {
    setSelectedEmployee(employee)
    setFormData({
      employee_code: employee.employee_code,
      first_name: employee.first_name,
      last_name: employee.last_name,
      department: employee.department || '',
      position_id: employee.position_id ?? null,
      lunch_break_hours: employee.lunch_break_hours ?? 1,
      status: employee.status,
    })
    setOpenDialog(true)
  }

  const handleSubmit = () => {
    if (selectedEmployee) {
      updateMutation.mutate({ id: selectedEmployee.id, data: formData })
    } else {
      createMutation.mutate(formData as EmployeeCreate)
    }
  }

  const totalPages = data ? Math.ceil(data.total / limit) : 0

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
        <Typography variant="h4">Employees</Typography>
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={handleOpenCreate}
        >
          Add Employee
        </Button>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          Failed to load employees
        </Alert>
      )}

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Code</TableCell>
              <TableCell>First Name</TableCell>
              <TableCell>Last Name</TableCell>
              <TableCell>Department</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {isLoading ? (
              <TableRow>
                <TableCell colSpan={6} align="center">
                  <CircularProgress />
                </TableCell>
              </TableRow>
            ) : data?.items.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} align="center">
                  No employees found
                </TableCell>
              </TableRow>
            ) : (
              data?.items.map((employee) => (
                <TableRow key={employee.id}>
                  <TableCell>{employee.employee_code}</TableCell>
                  <TableCell>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <PersonIcon fontSize="small" />
                      {employee.first_name}
                    </Box>
                  </TableCell>
                  <TableCell>{employee.last_name}</TableCell>
                  <TableCell>{employee.department || '-'}</TableCell>
                  <TableCell>
                    <Chip
                      label={employee.status}
                      color={employee.status === 'Active' ? 'success' : 'default'}
                      size="small"
                    />
                  </TableCell>
                  <TableCell>
                    <IconButton
                      size="small"
                      onClick={() => handleOpenEdit(employee)}
                    >
                      <EditIcon />
                    </IconButton>
                  </TableCell>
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

      <Dialog open={openDialog} onClose={() => setOpenDialog(false)} maxWidth="sm" fullWidth>
        <DialogTitle>
          {selectedEmployee ? 'Edit Employee' : 'Add Employee'}
        </DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: 2 }}>
            <TextField
              label="Employee Code"
              required
              fullWidth
              value={formData.employee_code}
              onChange={(e) => setFormData({ ...formData, employee_code: e.target.value })}
              disabled={!!selectedEmployee}
            />
            <TextField
              label="First Name"
              required
              fullWidth
              value={formData.first_name}
              onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
            />
            <TextField
              label="Last Name"
              required
              fullWidth
              value={formData.last_name}
              onChange={(e) => setFormData({ ...formData, last_name: e.target.value })}
            />
            <TextField
              label="Department"
              fullWidth
              value={formData.department}
              onChange={(e) => setFormData({ ...formData, department: e.target.value })}
            />
            <FormControl fullWidth>
              <InputLabel>Position</InputLabel>
              <Select
                label="Position"
                value={formData.position_id ?? ''}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    position_id: e.target.value === '' ? null : Number(e.target.value),
                  })
                }
              >
                <MenuItem value="">(None)</MenuItem>
                {(positions || []).map((p: Position) => (
                  <MenuItem key={p.id} value={p.id}>
                    {p.name}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            <TextField
              label="Lunch break (hours)"
              type="number"
              inputProps={{ min: 0, step: 0.25 }}
              value={formData.lunch_break_hours ?? 1}
              onChange={(e) =>
                setFormData({
                  ...formData,
                  lunch_break_hours: e.target.value === '' ? 1 : Number(e.target.value),
                })
              }
              helperText="Default: 1 hour"
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={handleSubmit}
            disabled={
              !formData.employee_code ||
              !formData.first_name ||
              !formData.last_name ||
              createMutation.isPending ||
              updateMutation.isPending
            }
          >
            {createMutation.isPending || updateMutation.isPending ? (
              <CircularProgress size={24} />
            ) : (
              selectedEmployee ? 'Update' : 'Create'
            )}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
