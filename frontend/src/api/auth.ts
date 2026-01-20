/**
 * Authentication API
 */
import apiClient from './client';

export interface LoginCredentials {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface UserInfo {
  id: number;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: string[];
}

export const authAPI = {
  /**
   * Login user
   * FastAPI OAuth2PasswordRequestForm requires form-urlencoded
   */
  login: async (credentials: LoginCredentials): Promise<TokenResponse> => {
    // Create URLSearchParams for form-urlencoded
    const formData = new URLSearchParams();
    formData.append('username', credentials.username);
    formData.append('password', credentials.password);
    
    // Try JSON endpoint first if available
    try {
      const jsonResponse = await apiClient.post<TokenResponse>('/auth/login/json', {
        username: credentials.username,
        password: credentials.password,
      });
      return jsonResponse.data;
    } catch (jsonError: any) {
      // Fallback to form-urlencoded OAuth2 endpoint
      const response = await apiClient.post<TokenResponse>(
        '/auth/login',
        formData.toString(),
        {
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
          },
        }
      );
      return response.data;
    }
  },

  /**
   * Get current user info
   */
  getMe: async (): Promise<UserInfo> => {
    const response = await apiClient.get<UserInfo>('/auth/me');
    return response.data;
  },

  /**
   * Logout (client-side only)
   */
  logout: () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('user');
  },
};
