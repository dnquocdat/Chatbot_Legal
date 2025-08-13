import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import ChatInterface from './components/ChatInterface';
import AdminDashboard from './components/AdminDashboard';

function App() {
  return (
    <Router>
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
        <div className="container mx-auto px-4 py-8">
          <header className="text-center mb-8">
            <h1 className="text-4xl font-bold text-gray-800 mb-2">
              Chatbot Pháp Luật Giao Thông
            </h1>
            <p className="text-lg text-gray-600">
              Trợ lý AI chuyên về luật giao thông đường bộ Việt Nam
            </p>
          </header>
                    
          <main>
            <Routes>
              <Route path="/" element={<ChatInterface />} />
              <Route path="/admin" element={<AdminDashboard />} />
            </Routes>
          </main>
          
          <footer className="text-center mt-12 text-gray-500">
            <p>© 2024 Chatbot Pháp Luật Giao Thông. Được xây dựng với FastAPI, React và AI.</p>
          </footer>
        </div>
      </div>
    </Router>
  );
}

export default App; 