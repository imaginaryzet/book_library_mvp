/**
 * Типы, синхронизированные со спецификацией OpenAPI сервера FastAPI.
 * Для автоматической перегенерации при запущенном backend выполните:
 *   npm run gen:api
 */
export type Role = 'guest' | 'user' | 'admin'
export type BookStatus = 'active' | 'deleted'

export interface UserResponse {
  id: number
  email: string
  full_name: string
  role: Role
}

export interface TokenResponse {
  access_token: string
  token_type: string
  user: UserResponse
}

export interface BookResponse {
  id: number
  title: string
  author: string
  genre: string
  isbn: string | null
  year: number | null
  description: string | null
  status: BookStatus
  original_filename: string | null
  content_type: string | null
  in_shelf: boolean
}

export interface MetadataPreviewResponse {
  filename: string
  format: string
  size_bytes: number
  title: string | null
  author: string | null
  genre: string | null
  isbn: string | null
  year: number | null
  matches: BookResponse[]
}

export interface UploadResult {
  status: 'created' | 'duplicate_found'
  book: BookResponse | null
  message: string | null
  matches: BookResponse[]
}

export interface BookUpdateInput {
  title?: string
  author?: string
  genre?: string
  isbn?: string | null
  year?: number | null
  description?: string | null
}
