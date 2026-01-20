/**
 * Rule page
 * Configure default SHIFT rules:
 * - Weekend1 / Weekend2
 * - Work start/end time
 */
import { useEffect, useMemo, useState } from 'react'
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  TextField,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { rulesAPI } from '../api'

const WEEK_DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'] as const

export default function Rules() {
  const qc = useQueryClient()
  const { data, isLoading, error } = useQuery({
    queryKey: ['rules', 'shift'],
    queryFn: () => rulesAPI.getShift(),
  })

  const initial = useMemo(() => {
    const weekend1 = data?.weekend_days?.[0] || 'Friday'
    const weekend2 = data?.weekend_days?.[1] || 'Saturday'
    return {
      weekend1,
      weekend2,
      work_start_time: data?.work_start_time || '09:00',
      work_end_time: data?.work_end_time || '17:00',
    }
  }, [data])

  const [form, setForm] = useState(initial)

  useEffect(() => {
    setForm(initial)
  }, [initial])

  const saveMutation = useMutation({
    mutationFn: () => rulesAPI.updateShift(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['rules'] })
    },
  })

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Rule
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Configure default weekend days and working hours used by timesheet calculation.
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          Failed to load rules
        </Alert>
      )}

      <Paper sx={{ p: 3, maxWidth: 700 }}>
        {isLoading ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
            <CircularProgress />
          </Box>
        ) : (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            <FormControl fullWidth>
              <InputLabel>Weekend1</InputLabel>
              <Select
                label="Weekend1"
                value={form.weekend1}
                onChange={(e) => setForm({ ...form, weekend1: e.target.value })}
              >
                {WEEK_DAYS.map((d) => (
                  <MenuItem key={d} value={d}>
                    {d}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>

            <FormControl fullWidth>
              <InputLabel>Weekend2</InputLabel>
              <Select
                label="Weekend2"
                value={form.weekend2}
                onChange={(e) => setForm({ ...form, weekend2: e.target.value })}
              >
                {WEEK_DAYS.map((d) => (
                  <MenuItem key={d} value={d}>
                    {d}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>

            <TextField
              label="Work start time"
              type="time"
              value={form.work_start_time}
              onChange={(e) => setForm({ ...form, work_start_time: e.target.value })}
              InputLabelProps={{ shrink: true }}
              inputProps={{ step: 60 }}
            />
            <TextField
              label="Work end time"
              type="time"
              value={form.work_end_time}
              onChange={(e) => setForm({ ...form, work_end_time: e.target.value })}
              InputLabelProps={{ shrink: true }}
              inputProps={{ step: 60 }}
            />

            <Box sx={{ display: 'flex', gap: 2, mt: 1 }}>
              <Button
                variant="contained"
                onClick={() => saveMutation.mutate()}
                disabled={saveMutation.isPending || form.weekend1 === form.weekend2}
              >
                {saveMutation.isPending ? <CircularProgress size={24} /> : 'Save'}
              </Button>
              {form.weekend1 === form.weekend2 && (
                <Alert severity="warning" sx={{ py: 0, alignItems: 'center' }}>
                  Weekend1 and Weekend2 must be different
                </Alert>
              )}
            </Box>
          </Box>
        )}
      </Paper>
    </Box>
  )
}

