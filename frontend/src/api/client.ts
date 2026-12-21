import type {
  BookResponse,
  HistoryEntry,
  BookUpdateInput,
  MetadataPreviewResponse,
  Role,
  TokenResponse,
  UploadResult,
  UserResponse
} from './schema'

const TOKEN_KEY = 'library_jwt_token'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers = new Headers(init.headers)
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (!(init.body instanceof FormData) && init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const resp = await fetch(path, { ...init, headers })
  if (!resp.ok) {
    let detail = `Ошибка запроса (${resp.status})`
    try {
      const data = await resp.json()
      if (Array.isArray(data?.detail)) {
        const field = data.detail[0]?.loc?.at(-1)
        const messages: Record<string, string> = {
          email: "Укажите адрес электронной почты с доменом.",
          full_name: "Имя должно содержать от 2 до 120 символов.",
          year: "Укажите год от 1000 до 2100.",
          password: "Проверьте длину пароля.",
        }
        detail = messages[field] ?? "Проверьте заполнение полей и длину текста."
      } else if (typeof data?.detail === 'string') {
        detail = data.detail
      }
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail)
  }
  if (resp.status === 204) {
    return undefined as T
  }
  return (await resp.json()) as T
}

export const api = {
  login(email: string, password: string) {
    return request<TokenResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    })
  },
  register(email: string, fullName: string, password: string) {
    return request<TokenResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, full_name: fullName, password })
    })
  },
  me() {
    return request<UserResponse>('/api/auth/me')
  },
  listGenres() {
    return request<string[]>('/api/genres')
  },
  searchBooks(params: { q?: string; genre?: string; year?: string | number }) {
    const query = new URLSearchParams()
    if (params.q?.trim()) query.set('q', params.q.trim())
    if (params.genre?.trim()) query.set('genre', params.genre.trim())
    const yearStr = String(params.year ?? '').trim(); if (yearStr) query.set('year', yearStr)
    const suffix = query.toString() ? `?${query.toString()}` : ''
    return request<BookResponse[]>(`/api/books${suffix}`)
  },
  inspectBook(file: File) {
    const form = new FormData()
    form.append('file', file)
    return request<MetadataPreviewResponse>('/api/books/inspect', {
      method: 'POST',
      body: form
    })
  },
  uploadBook(form: FormData) {
    return request<UploadResult>('/api/books/upload', {
      method: 'POST',
      body: form
    })
  },
  updateBook(bookId: number, patch: BookUpdateInput) {
    return request<BookResponse>(`/api/books/${bookId}`, {
      method: 'PATCH',
      body: JSON.stringify(patch)
    })
  },
  deleteBook(bookId: number) {
    return request<{ status: string; file_removed_from_storage: boolean }>(`/api/books/${bookId}`, {
      method: 'DELETE'
    })
  },
  getShelf() {
    return request<BookResponse[]>('/api/shelf')
  },
  addToShelf(bookId: number) {
    return request<void>(`/api/shelf/${bookId}`, { method: 'POST' })
  },
  removeFromShelf(bookId: number) {
    return request<void>(`/api/shelf/${bookId}`, { method: 'DELETE' })
  },
  history(bookId: number) {
    return request<HistoryEntry[]>(`/api/books/${bookId}/history`)
  },
  listUsers() {
    return request<UserResponse[]>('/api/admin/users')
  },
  changeRole(userId: number, role: Role) {
    return request<UserResponse>(`/api/admin/users/${userId}/role`, {
      method: 'PATCH',
      body: JSON.stringify({ role })
    })
  },
  retryDeletions() {
    return request<{ deleted_files: number }>('/api/admin/retry-deletions', { method: 'POST' })
  },
  downloadUrl(bookId: number) {
    return `/api/books/${bookId}/download`
  }
}
