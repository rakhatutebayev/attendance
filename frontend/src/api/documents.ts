/**
 * Documents API (Leave/Sick/Permission)
 */
import apiClient from './client';

export interface Document {
  id: number;
  employee_id: number;
  document_type: string;
  start_date: string; // YYYY-MM-DD
  end_date: string; // YYYY-MM-DD
  status: string;
  duration_days?: number;
  remarks?: string;
  approved_at?: string;
  rejection_reason?: string;
}

export interface DocumentCreate {
  employee_id: number;
  document_type: string; // ANNUAL_LEAVE, SICK_LEAVE, UNPAID_LEAVE, ATTENDANCE_ADJUSTMENT
  start_date: string;
  end_date: string;
  remarks?: string;
}

export interface DocumentListResponse {
  total: number;
  items: Document[];
}

export const documentsAPI = {
  /**
   * List documents
   */
  list: async (params?: {
    employee_id?: number;
    status?: string;
    document_type?: string;
    skip?: number;
    limit?: number;
  }): Promise<DocumentListResponse> => {
    const response = await apiClient.get<DocumentListResponse>('/documents', { params });
    return response.data;
  },

  /**
   * Create document (Draft)
   */
  create: async (data: DocumentCreate): Promise<Document> => {
    const response = await apiClient.post<Document>('/documents', data);
    return response.data;
  },

  /**
   * Update document (Draft only)
   */
  update: async (
    id: number,
    data: Partial<Pick<DocumentCreate, 'employee_id' | 'document_type' | 'start_date' | 'end_date' | 'remarks'>>
  ): Promise<{ id: number; status: string }> => {
    const response = await apiClient.put(`/documents/${id}`, data);
    return response.data;
  },

  /**
   * Submit document (Draft -> Submitted)
   */
  submit: async (id: number): Promise<{ status: string }> => {
    const response = await apiClient.post(`/documents/${id}/submit`);
    return response.data;
  },

  /**
   * Approve document (Submitted -> Approved)
   */
  approve: async (id: number): Promise<{ status: string; affects_timesheet: boolean }> => {
    const response = await apiClient.post(`/documents/${id}/approve`);
    return response.data;
  },

  /**
   * Reject document (Submitted -> Rejected)
   */
  reject: async (id: number, rejection_reason: string): Promise<{ status: string; affects_timesheet: boolean }> => {
    const response = await apiClient.post(`/documents/${id}/reject`, { rejection_reason });
    return response.data;
  },
};
