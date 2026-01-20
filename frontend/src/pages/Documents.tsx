/**
 * Documents Page
 * Manage leave/sick/permission documents with approval workflow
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
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  MenuItem,
  Alert,
  CircularProgress,
  FormControl,
  InputLabel,
  Select,
} from '@mui/material'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { documentsAPI, employeesAPI, Document, DocumentCreate } from '../api'
import AddIcon from '@mui/icons-material/Add'
import EditIcon from '@mui/icons-material/Edit'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import CancelIcon from '@mui/icons-material/Cancel'
import { formatDate } from '../utils/datetime'

const DOCUMENT_TYPES = [
  { value: 'ANNUAL_LEAVE', label: 'Annual Leave' },
  { value: 'SICK_LEAVE', label: 'Sick Leave' },
  { value: 'UNPAID_LEAVE', label: 'Unpaid Leave' },
  { value: 'ATTENDANCE_ADJUSTMENT', label: 'Attendance Adjustment' },
]

export default function Documents() {
  const [openDialog, setOpenDialog] = useState(false)
  const [openEditDialog, setOpenEditDialog] = useState(false)
  const [openApproveDialog, setOpenApproveDialog] = useState(false)
  const [openRejectDialog, setOpenRejectDialog] = useState(false)
  const [selectedDocument, setSelectedDocument] = useState<Document | null>(null)
  const [rejectionReason, setRejectionReason] = useState('')
  const [formData, setFormData] = useState<Partial<DocumentCreate>>({
    employee_id: 0,
    document_type: 'ANNUAL_LEAVE',
    start_date: '',
    end_date: '',
    remarks: '',
  })

  const queryClient = useQueryClient()

  const { data: documents, isLoading } = useQuery({
    queryKey: ['documents', {}],
    queryFn: () => documentsAPI.list({ limit: 100 }),
  })

  const { data: employees } = useQuery({
    queryKey: ['employees'],
    queryFn: () => employeesAPI.list({ limit: 1000 }),
  })

  const createMutation = useMutation({
    mutationFn: (data: DocumentCreate) => documentsAPI.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] })
      setOpenDialog(false)
      resetForm()
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<DocumentCreate> }) => documentsAPI.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] })
      setOpenEditDialog(false)
      setSelectedDocument(null)
      resetForm()
    },
  })

  const submitMutation = useMutation({
    mutationFn: (id: number) => documentsAPI.submit(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
  })

  const approveMutation = useMutation({
    mutationFn: (id: number) => documentsAPI.approve(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] })
      setOpenApproveDialog(false)
    },
  })

  const rejectMutation = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) =>
      documentsAPI.reject(id, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] })
      setOpenRejectDialog(false)
      setRejectionReason('')
    },
  })

  const resetForm = () => {
    setFormData({
      employee_id: 0,
      document_type: 'ANNUAL_LEAVE',
      start_date: '',
      end_date: '',
      remarks: '',
    })
  }

  const handleOpenEdit = (doc: Document) => {
    setSelectedDocument(doc)
    setFormData({
      employee_id: doc.employee_id,
      document_type: doc.document_type,
      start_date: doc.start_date || '',
      end_date: doc.end_date || '',
      remarks: doc.remarks || '',
    })
    setOpenEditDialog(true)
  }

  const handleApprove = (doc: Document) => {
    setSelectedDocument(doc)
    setOpenApproveDialog(true)
  }

  const handleReject = (doc: Document) => {
    setSelectedDocument(doc)
    setOpenRejectDialog(true)
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'Approved':
        return 'success'
      case 'Rejected':
        return 'error'
      case 'Submitted':
        return 'warning'
      default:
        return 'default'
    }
  }

  return (
    <Box>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
          <Typography variant="h4">Documents</Typography>
          <Button
            variant="contained"
            startIcon={<AddIcon />}
            onClick={() => setOpenDialog(true)}
          >
            Create Document
          </Button>
        </Box>

        <TableContainer component={Paper}>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Employee</TableCell>
                <TableCell>Type</TableCell>
                <TableCell>Start</TableCell>
                <TableCell>End</TableCell>
                <TableCell>Duration</TableCell>
                <TableCell>Status</TableCell>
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
              ) : documents?.items.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={7} align="center">
                    No documents found
                  </TableCell>
                </TableRow>
              ) : (
                documents?.items.map((doc) => (
                  <TableRow key={doc.id}>
                    <TableCell>{doc.employee_id}</TableCell>
                    <TableCell>{doc.document_type.replace(/_/g, ' ')}</TableCell>
                    <TableCell>{formatDate(doc.start_date)}</TableCell>
                    <TableCell>{formatDate(doc.end_date)}</TableCell>
                    <TableCell>
                      {doc.duration_days ? `${doc.duration_days} days` : '-'}
                    </TableCell>
                    <TableCell>
                      <Chip
                        label={doc.status}
                        color={getStatusColor(doc.status) as any}
                        size="small"
                      />
                    </TableCell>
                    <TableCell>
                      {doc.status === 'Draft' && (
                        <IconButton size="small" onClick={() => handleOpenEdit(doc)} title="Edit">
                          <EditIcon />
                        </IconButton>
                      )}
                      {doc.status === 'Draft' && (
                        <Button
                          size="small"
                          onClick={() => submitMutation.mutate(doc.id)}
                          disabled={submitMutation.isPending}
                        >
                          Submit
                        </Button>
                      )}
                      {doc.status === 'Submitted' && (
                        <Box sx={{ display: 'flex', gap: 1 }}>
                          <IconButton
                            size="small"
                            color="success"
                            onClick={() => handleApprove(doc)}
                            disabled={approveMutation.isPending}
                          >
                            <CheckCircleIcon />
                          </IconButton>
                          <IconButton
                            size="small"
                            color="error"
                            onClick={() => handleReject(doc)}
                            disabled={rejectMutation.isPending}
                          >
                            <CancelIcon />
                          </IconButton>
                        </Box>
                      )}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </TableContainer>

        {/* Create Dialog */}
        <Dialog open={openDialog} onClose={() => setOpenDialog(false)} maxWidth="sm" fullWidth>
          <DialogTitle>Create Document</DialogTitle>
          <DialogContent>
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: 2 }}>
              <FormControl fullWidth>
                <InputLabel>Employee</InputLabel>
                <Select
                  value={formData.employee_id}
                  label="Employee"
                  onChange={(e) => setFormData({ ...formData, employee_id: e.target.value as number })}
                >
                  {employees?.items.map((emp) => (
                    <MenuItem key={emp.id} value={emp.id}>
                      {emp.employee_code} - {(emp.first_name + ' ' + emp.last_name).trim()}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <FormControl fullWidth>
                <InputLabel>Document Type</InputLabel>
                <Select
                  value={formData.document_type}
                  label="Document Type"
                  onChange={(e) => setFormData({ ...formData, document_type: e.target.value })}
                >
                  {DOCUMENT_TYPES.map((type) => (
                    <MenuItem key={type.value} value={type.value}>
                      {type.label}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <TextField
                label="Start Date"
                type="date"
                fullWidth
                required
                InputLabelProps={{ shrink: true }}
                value={formData.start_date}
                onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
              />
              <TextField
                label="End Date"
                type="date"
                fullWidth
                required
                InputLabelProps={{ shrink: true }}
                value={formData.end_date}
                onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
              />
              <TextField
                label="Remarks"
                multiline
                rows={3}
                fullWidth
                value={formData.remarks}
                onChange={(e) => setFormData({ ...formData, remarks: e.target.value })}
              />
            </Box>
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
            <Button
              variant="contained"
              onClick={() => createMutation.mutate(formData as DocumentCreate)}
              disabled={!formData.employee_id || !formData.start_date || !formData.end_date || createMutation.isPending}
            >
              {createMutation.isPending ? <CircularProgress size={24} /> : 'Create'}
            </Button>
          </DialogActions>
        </Dialog>

        {/* Edit Dialog */}
        <Dialog open={openEditDialog} onClose={() => setOpenEditDialog(false)} maxWidth="sm" fullWidth>
          <DialogTitle>Edit Document</DialogTitle>
          <DialogContent>
            <Alert severity="info" sx={{ mt: 2 }}>
              You can edit only Draft documents.
            </Alert>
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: 2 }}>
              <FormControl fullWidth>
                <InputLabel>Employee</InputLabel>
                <Select
                  value={formData.employee_id}
                  label="Employee"
                  onChange={(e) => setFormData({ ...formData, employee_id: e.target.value as number })}
                >
                  {employees?.items.map((emp) => (
                    <MenuItem key={emp.id} value={emp.id}>
                      {emp.employee_code} - {(emp.first_name + ' ' + emp.last_name).trim()}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <FormControl fullWidth>
                <InputLabel>Document Type</InputLabel>
                <Select
                  value={formData.document_type}
                  label="Document Type"
                  onChange={(e) => setFormData({ ...formData, document_type: e.target.value })}
                >
                  {DOCUMENT_TYPES.map((type) => (
                    <MenuItem key={type.value} value={type.value}>
                      {type.label}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <TextField
                label="Start Date"
                type="date"
                fullWidth
                required
                InputLabelProps={{ shrink: true }}
                value={formData.start_date}
                onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
              />
              <TextField
                label="End Date"
                type="date"
                fullWidth
                required
                InputLabelProps={{ shrink: true }}
                value={formData.end_date}
                onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
              />
              <TextField
                label="Remarks"
                multiline
                rows={3}
                fullWidth
                value={formData.remarks}
                onChange={(e) => setFormData({ ...formData, remarks: e.target.value })}
              />
            </Box>
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setOpenEditDialog(false)}>Cancel</Button>
            <Button
              variant="contained"
              onClick={() =>
                selectedDocument &&
                updateMutation.mutate({
                  id: selectedDocument.id,
                  data: {
                    employee_id: formData.employee_id,
                    document_type: formData.document_type,
                    start_date: formData.start_date,
                    end_date: formData.end_date,
                    remarks: formData.remarks,
                  } as any,
                })
              }
              disabled={
                !selectedDocument ||
                !formData.employee_id ||
                !formData.start_date ||
                !formData.end_date ||
                updateMutation.isPending
              }
            >
              {updateMutation.isPending ? <CircularProgress size={24} /> : 'Save'}
            </Button>
          </DialogActions>
        </Dialog>

        {/* Approve Dialog */}
        <Dialog open={openApproveDialog} onClose={() => setOpenApproveDialog(false)}>
          <DialogTitle>Approve Document</DialogTitle>
          <DialogContent>
            <Alert severity="info" sx={{ mb: 2 }}>
              Approved documents will affect timesheet calculations.
            </Alert>
            <Typography>
              Are you sure you want to approve this document?
            </Typography>
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setOpenApproveDialog(false)}>Cancel</Button>
            <Button
              variant="contained"
              color="success"
              onClick={() => selectedDocument && approveMutation.mutate(selectedDocument.id)}
              disabled={approveMutation.isPending}
            >
              {approveMutation.isPending ? <CircularProgress size={24} /> : 'Approve'}
            </Button>
          </DialogActions>
        </Dialog>

        {/* Reject Dialog */}
        <Dialog open={openRejectDialog} onClose={() => setOpenRejectDialog(false)} maxWidth="sm" fullWidth>
          <DialogTitle>Reject Document</DialogTitle>
          <DialogContent>
            <Alert severity="warning" sx={{ mb: 2 }}>
              Rejected documents will NOT affect timesheet calculations.
            </Alert>
            <TextField
              label="Rejection Reason"
              multiline
              rows={3}
              fullWidth
              required
              value={rejectionReason}
              onChange={(e) => setRejectionReason(e.target.value)}
              sx={{ mt: 2 }}
            />
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setOpenRejectDialog(false)}>Cancel</Button>
            <Button
              variant="contained"
              color="error"
              onClick={() =>
                selectedDocument &&
                rejectMutation.mutate({ id: selectedDocument.id, reason: rejectionReason })
              }
              disabled={!rejectionReason || rejectMutation.isPending}
            >
              {rejectMutation.isPending ? <CircularProgress size={24} /> : 'Reject'}
            </Button>
          </DialogActions>
        </Dialog>
      </Box>
  )
}
