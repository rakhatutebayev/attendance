/**
 * Organization -> Position
 * Reference catalog for job positions
 */
import { useMemo, useState } from 'react'
import {
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import AddIcon from '@mui/icons-material/Add'
import EditIcon from '@mui/icons-material/Edit'

import { positionsAPI, Position } from '../api'

export default function OrganizationPositions() {
  const [open, setOpen] = useState(false)
  const [selected, setSelected] = useState<Position | null>(null)
  const [name, setName] = useState('')

  const qc = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['positions', { include_inactive: true }],
    queryFn: () => positionsAPI.list({ include_inactive: true }),
  })

  const createMutation = useMutation({
    mutationFn: (payload: { name: string }) => positionsAPI.create(payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['positions'] })
      setOpen(false)
      setSelected(null)
      setName('')
    },
  })

  const updateMutation = useMutation({
    mutationFn: (payload: { id: number; name?: string; is_active?: boolean }) =>
      positionsAPI.update(payload.id, { name: payload.name, is_active: payload.is_active }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['positions'] })
      setOpen(false)
      setSelected(null)
      setName('')
    },
  })

  const sorted = useMemo(() => {
    return (data || []).slice().sort((a, b) => a.name.localeCompare(b.name))
  }, [data])

  const openCreate = () => {
    setSelected(null)
    setName('')
    setOpen(true)
  }

  const openEdit = (p: Position) => {
    setSelected(p)
    setName(p.name)
    setOpen(true)
  }

  const submit = () => {
    const trimmed = name.trim()
    if (!trimmed) return
    if (selected) {
      updateMutation.mutate({ id: selected.id, name: trimmed })
    } else {
      createMutation.mutate({ name: trimmed })
    }
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
        <Typography variant="h4">Position</Typography>
        <Button variant="contained" startIcon={<AddIcon />} onClick={openCreate}>
          Add Position
        </Button>
      </Box>

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Name</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {isLoading ? (
              <TableRow>
                <TableCell colSpan={3} align="center">
                  <CircularProgress />
                </TableCell>
              </TableRow>
            ) : sorted.length === 0 ? (
              <TableRow>
                <TableCell colSpan={3} align="center">
                  No positions found
                </TableCell>
              </TableRow>
            ) : (
              sorted.map((p) => (
                <TableRow key={p.id}>
                  <TableCell>{p.name}</TableCell>
                  <TableCell>
                    <Chip label={p.is_active ? 'Active' : 'Inactive'} color={p.is_active ? 'success' : 'default'} size="small" />
                  </TableCell>
                  <TableCell>
                    <IconButton size="small" onClick={() => openEdit(p)} title="Edit">
                      <EditIcon />
                    </IconButton>
                    <Button
                      size="small"
                      variant="outlined"
                      sx={{ ml: 1 }}
                      onClick={() => updateMutation.mutate({ id: p.id, is_active: !p.is_active })}
                      disabled={updateMutation.isPending}
                    >
                      {p.is_active ? 'Deactivate' : 'Activate'}
                    </Button>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </TableContainer>

      <Dialog open={open} onClose={() => setOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>{selected ? 'Edit Position' : 'Add Position'}</DialogTitle>
        <DialogContent>
          <TextField
            label="Name"
            fullWidth
            required
            sx={{ mt: 2 }}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={submit}
            disabled={!name.trim() || createMutation.isPending || updateMutation.isPending}
          >
            {createMutation.isPending || updateMutation.isPending ? <CircularProgress size={24} /> : 'Save'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}

