import React, { useState, useEffect } from 'react';
import { adminAPI } from '../services/adminApi';

const AdminDashboard = () => {
  const [documents, setDocuments] = useState([]);
  const [uploadStatus, setUploadStatus] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [stats, setStats] = useState({
    totalDocuments: 0,
    totalChunks: 0,
    lastUpdated: null
  });

  useEffect(() => {
    loadDocuments();
    loadStats();
  }, []);

  const loadDocuments = async () => {
    try {
      const response = await adminAPI.getDocuments();
      setDocuments(response.documents || []);
    } catch (error) {
      console.error('Lỗi khi tải documents:', error);
    }
  };

  const loadIndexHealth = async () => {
    try {
      const indexHealth = await adminAPI.getIndexHealth();
      setStats((prev) => ({ ...prev, indexHealth }));
    } catch (error) {
      console.error('Lỗi khi tải index health:', error);
    }
  };

  const loadStats = async () => {
    try {
      const response = await adminAPI.getStats();
      setStats(response);
      if (!response.indexHealth) {
        await loadIndexHealth();
      }
    } catch (error) {
      console.error('Lỗi khi tải thống kê:', error);
    }
  };

  const handleFileUpload = async () => {
    if (!selectedFile) return;

    setIsProcessing(true);
    setUploadStatus('Đang upload và xử lý...');
    
    try {
      const response = await adminAPI.uploadDocument(selectedFile);
      setUploadStatus(`Upload thành công: ${response.filename}`);
      setSelectedFile(null);
      
      // Reset file input.
      const fileInput = document.getElementById('admin-file-input');
      if (fileInput) fileInput.value = '';
      
      // Reload data.
      loadDocuments();
      loadStats();
      
    } catch (error) {
      setUploadStatus(`Lỗi upload: ${error.message}`);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file && file.type === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document') {
      setSelectedFile(file);
      setUploadStatus('');
    } else {
      setUploadStatus('Vui lòng chọn file .docx');
      setSelectedFile(null);
    }
  };

  const handleDeleteDocument = async (filename) => {
    if (!window.confirm(`Bạn có chắc muốn xóa document "${filename}"?`)) return;
    
    try {
      await adminAPI.deleteDocument(filename);
      setUploadStatus(`Đã xóa document: ${filename}`);
      loadDocuments();
      loadStats();
    } catch (error) {
      setUploadStatus(`Lỗi khi xóa: ${error.message}`);
    }
  };

  const handleProcessAll = async () => {
    setIsProcessing(true);
    setUploadStatus('Đang xử lý tất cả documents...');
    
    try {
      const response = await adminAPI.processAllDocuments();
      setUploadStatus(response.message || 'Đã bắt đầu xử lý lại toàn bộ documents.');
      loadDocuments();
      loadStats();
    } catch (error) {
      setUploadStatus(`Lỗi khi xử lý: ${error.message}`);
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-6">
      <div className="bg-white rounded-lg shadow-lg p-6">
        <h1 className="text-3xl font-bold text-gray-800 mb-6">Admin Dashboard</h1>
        
        {/* Statistics */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
          <div className="bg-blue-50 p-4 rounded-lg">
            <h3 className="text-lg font-semibold text-blue-800">Tổng Documents</h3>
            <p className="text-2xl font-bold text-blue-600">{stats.totalDocuments}</p>
          </div>
          <div className="bg-green-50 p-4 rounded-lg">
            <h3 className="text-lg font-semibold text-green-800">Tổng Chunks</h3>
            <p className="text-2xl font-bold text-green-600">{stats.totalChunks}</p>
          </div>
          <div className="bg-purple-50 p-4 rounded-lg">
            <h3 className="text-lg font-semibold text-purple-800">Cập nhật cuối</h3>
            <p className="text-sm text-purple-600">
              {stats.lastUpdated ? new Date(stats.lastUpdated).toLocaleString('vi-VN') : 'Chưa có'}
            </p>
          </div>
        </div>

        {stats.indexHealth && (
          <div className="text-xs text-gray-600 mb-8">
            Index health ({stats.indexHealth.status || 'unknown'}): {stats.indexHealth.indexed_files ?? 0}/{stats.indexHealth.total_files ?? 0} indexed, {stats.indexHealth.pending_files ?? 0} pending, {stats.indexHealth.error_files ?? 0} errors
          </div>
        )}

        {/* Upload Section */}
        <div className="bg-gray-50 p-6 rounded-lg mb-8">
          <h2 className="text-xl font-semibold mb-4">Upload Document Mới</h2>
          
          <div className="flex items-center space-x-4 mb-4">
            <input
              id="admin-file-input"
              type="file"
              accept=".docx"
              onChange={handleFileChange}
              className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
            />
            <button
              onClick={handleFileUpload}
              disabled={!selectedFile || isProcessing}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
            >
              {isProcessing ? 'Đang xử lý...' : 'Upload'}
            </button>
          </div>
          
          {uploadStatus && (
            <div className="text-sm text-gray-600">{uploadStatus}</div>
          )}
        </div>

        {/* Actions */}
        <div className="flex space-x-4 mb-8">
          <button
            onClick={handleProcessAll}
            disabled={isProcessing}
            className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:bg-gray-400"
          >
            Xử lý tất cả Documents
          </button>
        </div>

        {/* Documents List */}
        <div>
          <h2 className="text-xl font-semibold mb-4">Documents đã upload</h2>
          <div className="overflow-x-auto">
            <table className="min-w-full bg-white border border-gray-200">
              <thead>
                <tr className="bg-gray-50">
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Tên file
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Kích thước
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Ngày upload
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Thao tác
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {documents.map((doc, index) => (
                  <tr key={index}>
                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                      {doc.filename}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {doc.size ? `${(doc.size / 1024).toFixed(1)} KB` : 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {doc.upload_date ? new Date(doc.upload_date).toLocaleDateString('vi-VN') : 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium">
                      <button
                        onClick={() => handleDeleteDocument(doc.filename)}
                        className="text-red-600 hover:text-red-900"
                      >
                        Xóa
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AdminDashboard; 