/**
 * Employees API
 */
import apiClient from './client';

export interface Employee {
  id: number;
  employee_code: string;
  first_name: string;
  last_name: string;
  department?: string;
  position_id?: number | null;
  position_name?: string | null;
  lunch_break_hours?: number;
  status: string;
  joining_date?: string;
  photo_url?: string;
}

export interface EmployeeCreate {
  employee_code: string;
  first_name: string;
  last_name: string;
  department?: string;
  position_id?: number | null;
  lunch_break_hours?: number;
  joining_date?: string;
  status?: string;
}

export interface EmployeeListResponse {
  total: number;
  items: Employee[];
}

export const employeesAPI = {
  /**
   * List employees
   */
  list: async (params?: {
    skip?: number;
    limit?: number;
    status?: string;
    search?: string;
  }): Promise<EmployeeListResponse> => {
    const response = await apiClient.get<EmployeeListResponse>('/employees', { params });
    return response.data;
  },

  /**
   * Get employee by ID
   */
  get: async (id: number): Promise<Employee> => {
    const response = await apiClient.get<Employee>(`/employees/${id}`);
    return response.data;
  },

  /**
   * Create employee
   */
  create: async (data: EmployeeCreate): Promise<Employee> => {
    const response = await apiClient.post<Employee>('/employees', data);
    return response.data;
  },

  /**
   * Update employee
   */
  update: async (id: number, data: Partial<EmployeeCreate>): Promise<Employee> => {
    const response = await apiClient.put<Employee>(`/employees/${id}`, data);
    return response.data;
  },

  /**
   * Upload employee photo
   */
  uploadPhoto: async (id: number, file: File): Promise<void> => {
    const formData = new FormData();
    formData.append('file', file);
    await apiClient.post(`/employees/${id}/photo`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
  },
};
