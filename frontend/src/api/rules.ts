/**
 * Rules API (UI-friendly settings)
 */
import apiClient from './client'

export interface ShiftRules {
  policy_id: number
  weekend_days: string[]
  work_start_time: string // HH:MM
  work_end_time: string // HH:MM
}

export interface ShiftRulesUpdate {
  weekend1: string
  weekend2: string
  work_start_time: string
  work_end_time: string
}

export const rulesAPI = {
  getShift: async (): Promise<ShiftRules> => {
    const response = await apiClient.get<ShiftRules>('/rules/shift')
    return response.data
  },
  updateShift: async (payload: ShiftRulesUpdate): Promise<ShiftRules> => {
    const response = await apiClient.put<ShiftRules>('/rules/shift', payload)
    return response.data
  },
}

