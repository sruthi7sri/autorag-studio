import api from './api'

export const fetchHealth = async () => {
  const response = await api.get('/health/')
  return response.data
}
