const ACCESS_TOKEN_KEY = 'autorag_access_token'

export const getAccessToken = () => sessionStorage.getItem(ACCESS_TOKEN_KEY)

export const setAccessToken = (token) => {
  if (!token) return
  sessionStorage.setItem(ACCESS_TOKEN_KEY, token)
}

export const clearAccessToken = () => {
  sessionStorage.removeItem(ACCESS_TOKEN_KEY)
}

export const isAuthenticated = () => Boolean(getAccessToken())

