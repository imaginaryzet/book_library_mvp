import type { components } from './generated'

type Schemas = components['schemas']
export type Role = Schemas['Role']
export type BookStatus = Schemas['BookStatus']
export type BookResponse = Schemas['BookResponse']
export type BookUpdateInput = Schemas['BookUpdateInput']
export type MetadataPreviewResponse = Schemas['MetadataPreviewResponse']
export type UploadResult = Schemas['UploadResult']
export type UserResponse = Schemas['UserResponse']
export type TokenResponse = Schemas['TokenResponse']
export type HistoryEntry = Omit<Schemas['HistoryEntryResponse'], 'changes'> & {
  changes: Record<string, { old: unknown; new: unknown }>
}
