import axios from 'axios';

const API_BASE_URL = "http://localhost:8000/api"

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const chatAPI = {
  sendMessage: async (question) => {
    try {
      const response = await api.post('/chat', { question });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Lỗi khi gửi tin nhắn');
    }
  },

  checkHealth: async () => {
    try {
      const response = await api.get('/health');
      return response.data;
    } catch (error) {
      throw new Error('API không khả dụng');
    }
  },
};

export default api; 