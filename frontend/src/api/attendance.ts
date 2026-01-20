/**
 * Attendance API
 */
import apiClient from './client';

export interface AttendanceTransaction {
  id: number;
  employee_code: string;
  device_sn: string;
  punch_time: string;
  verify_type?: number;
  ingested_at: string;
  // UI fields
  name?: string;
  status?: string | number;
  device?: string;
}

export interface AttendanceListResponse {
  total: number;
  items: AttendanceTransaction[];
}

export interface EmployeeAttendanceLogRow {
  id: string; // employee_code
  name: string;
  date: string; // YYYY-MM-DD
  check_in?: string | null;
  check_out?: string | null;
}

export interface EmployeeAttendanceLogResponse {
  total: number;
  items: EmployeeAttendanceLogRow[];
}

export const attendanceAPI = {
  /**
   * List attendance transactions
   */
  listTransactions: async (params?: {
    employee_code?: string;
    device_sn?: string;
    start_date?: string;
    end_date?: string;
    skip?: number;
    limit?: number;
  }): Promise<AttendanceListResponse> => {
    const response = await apiClient.get<AttendanceListResponse>('/attendance/transactions', { params });
    return response.data;
  },

  /**
   * List employee daily logs (Id | Name | Date | Check-In | Check-Out)
   */
  listEmployeeLogs: async (params?: {
    employee_code?: string;
    start_date?: string;
    end_date?: string;
    skip?: number;
    limit?: number;
    order_by?: 'id' | 'name' | 'date';
    order?: 'asc' | 'desc';
  }): Promise<EmployeeAttendanceLogResponse> => {
    const response = await apiClient.get<EmployeeAttendanceLogResponse>('/attendance/employee-logs', { params });
    return response.data;
  },
};
