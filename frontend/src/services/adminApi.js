import axios from 'axios';

const API_BASE_URL = "http://localhost:8000/api"

const adminApi = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const adminAPI = {
  uploadDocument: async (file) => {
    try {
      const formData = new FormData();
      formData.append('file', file);
      
      const response = await adminApi.post('/admin/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Lỗi khi upload file');
    }
  },

  getDocuments: async () => {
    try {
      const response = await adminApi.get('/admin/documents');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Lỗi khi lấy danh sách documents');
    }
  },

  deleteDocument: async (filename) => {
    try {
      const response = await adminApi.delete(`/admin/documents/${encodeURIComponent(filename)}`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Lỗi khi xóa document');
    }
  },

  processAllDocuments: async () => {
    try {
      const response = await adminApi.post('/admin/process-all', {});
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Lỗi khi xử lý documents');
    }
  },

  getStats: async () => {
    try {
      const response = await adminApi.get('/admin/stats');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Lỗi khi lấy thống kê');
    }
  },

  getIndexHealth: async () => {
    try {
      const response = await adminApi.get('/admin/index-health');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Lỗi khi lấy trạng thái index');
    }
  },

  checkHealth: async () => {
    try {
      const response = await adminApi.get('/admin/health');
      return response.data;
    } catch (error) {
      throw new Error('API không khả dụng');
    }
  },

};

export default adminApi; 