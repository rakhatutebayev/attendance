/**
 * Positions API (Organization -> Position)
 */
import apiClient from './client'

export interface Position {
  id: number
  name: string
  is_active: boolean
}

export const positionsAPI = {
  list: async (params?: { include_inactive?: boolean }): Promise<Position[]> => {
    const response = await apiClient.get<Position[]>('/positions', { params })
    return response.data
  },

  create: async (data: { name: string }): Promise<Position> => {
    const response = await apiClient.post<Position>('/positions', data)
    return response.data
  },

  update: async (id: number, data: { name?: string; is_active?: boolean }): Promise<Position> => {
    const response = await apiClient.put<Position>(`/positions/${id}`, data)
    return response.data
  },
}

