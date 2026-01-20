/**
 * Timesheets API
 */
import apiClient from './client';

export interface DailyTimesheet {
  id: number;
  employee_id: number;
  date: string;
  actual_check_in?: string;
  actual_check_out?: string;
  worked_hours?: number;
  normal_hours?: number;
  ot_regular_hours?: number;
  ot_night_hours?: number;
  ot_weekend_hours?: number;
  leave_type?: string;
  late_minutes?: number;
  early_leave_minutes?: number;
  status: string;
}

export interface MonthlyTimesheet {
  id: number;
  employee_id: number;
  year: number;
  month: number;
  working_days: number;
  present_days: number;
  paid_leave_days: number;
  sick_days: number;
  unpaid_days: number;
  total_normal_hours: number;
  total_ot_regular_hours: number;
  total_ot_night_hours: number;
  total_ot_weekend_hours: number;
  total_late_minutes: number;
}

export const timesheetsAPI = {
  /**
   * Get daily timesheets
   */
  getDaily: async (params?: {
    employee_id?: number;
    employee_ids?: string; // CSV: "1,2,3"
    start_date?: string;
    end_date?: string;
    skip?: number;
    limit?: number;
  }): Promise<{ total: number; items: DailyTimesheet[] }> => {
    const response = await apiClient.get('/timesheets/daily', { params });
    return response.data;
  },

  /**
   * Get monthly timesheets
   */
  getMonthly: async (params?: {
    employee_id?: number;
    year?: number;
    month?: number;
  }): Promise<MonthlyTimesheet[]> => {
    const response = await apiClient.get('/timesheets/monthly', { params });
    return response.data;
  },

  /**
   * Calculate timesheet for period
   */
  calculate: async (employee_id: number, start_date: string, end_date: string): Promise<any> => {
    const response = await apiClient.post(`/timesheets/calculate/${employee_id}`, null, {
      params: { start_date, end_date },
    });
    return response.data;
  },

  /**
   * Export payroll data
   */
  exportPayroll: async (period: string, format: 'csv' | 'excel' = 'csv'): Promise<{
    success: boolean;
    file_path: string;
    filename: string;
    records: number;
  }> => {
    const response = await apiClient.get('/timesheets/export/payroll', {
      params: { period, format },
    });
    return response.data;
  },
};
