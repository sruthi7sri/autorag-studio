import axios from 'axios'

const runtimeApi = axios.create({
  baseURL: import.meta.env.VITE_RAG_API_BASE_URL || 'http://localhost:8001/api/v1',
  timeout: 90000,
  headers: {
    'Content-Type': 'application/json',
  },
})

export default runtimeApi
