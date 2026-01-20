/**
 * Devices API
 */
import apiClient from './client';

export interface Device {
  id: number;
  serial_number: string;
  device_name?: string;
  ip_address: string;
  port: number;
  location?: string;
  timezone: string;
  is_online: boolean;
  last_seen?: string;
  last_sync?: string;
  firmware_version?: string;
  connection_mode: string;
}

export interface DeviceCreate {
  serial_number: string;
  device_name?: string;
  ip_address: string;
  port?: number;
  location?: string;
  timezone?: string;
  password?: string;
  connection_mode?: string;
}

export type DeviceUpdate = Partial<Omit<DeviceCreate, 'serial_number'>> & {
  // serial_number cannot be changed
};

export const devicesAPI = {
  /**
   * List devices
   */
  list: async (): Promise<Device[]> => {
    const response = await apiClient.get<Device[]>('/devices');
    return response.data;
  },

  /**
   * Get device by ID
   */
  get: async (id: number): Promise<Device> => {
    const response = await apiClient.get<Device>(`/devices/${id}`);
    return response.data;
  },

  /**
   * Create device
   */
  create: async (data: DeviceCreate): Promise<Device> => {
    const response = await apiClient.post<Device>('/devices', data);
    return response.data;
  },

  /**
   * Update device (serial_number cannot be changed)
   */
  update: async (id: number, data: DeviceUpdate): Promise<Device> => {
    const response = await apiClient.put<Device>(`/devices/${id}`, data);
    return response.data;
  },

  /**
   * Check device status (updates backend is_online/last_seen)
   */
  check: async (
    id: number
  ): Promise<{ success: boolean; device_id: number; is_online: boolean; last_seen?: string; error?: string }> => {
    const response = await apiClient.post(`/devices/${id}/check`);
    return response.data;
  },

  /**
   * Sync device (PULL mode)
   */
  sync: async (id: number): Promise<{ job_id: string; status_url: string }> => {
    const response = await apiClient.post(`/devices/sync/${id}`);
    return response.data;
  },

  /**
   * Sync employees to device (PUSH mode)
   */
  syncEmployees: async (id: number): Promise<{ success: boolean; synced: number }> => {
    const response = await apiClient.post(`/devices/sync/employees/${id}`);
    return response.data;
  },
};
