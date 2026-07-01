import axios from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export const api = axios.create({
  baseURL,
  timeout: 15000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('carreerpilote_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})
