<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../api/client'
import type { BookResponse } from '../api/schema'

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'uploaded'): void
  (e: 'picked-existing', book: BookResponse): void
}>()

const MAX_BYTES = 50 * 1024 * 1024
const ALLOWED_EXT = ['.epub', '.fb2', '.pdf']

const selectedFile = ref<File | null>(null)
const title = ref('')
const author = ref('')
const genre = ref('Без жанра')
const isbn = ref('')
const year = ref('')
const description = ref('')
const matches = ref<BookResponse[]>([])
const warningText = ref('')
const error = ref('')
const loading = ref(false)

async function onFileChange(event: Event) {
  error.value = ''
  warningText.value = ''
  matches.value = []
  selectedFile.value = null
  description.value = ''
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  const lower = file.name.toLowerCase()
  if (!ALLOWED_EXT.some((ext) => lower.endsWith(ext))) {
    error.value = 'Поддерживаются только файлы EPUB, FB2 и PDF.'
    selectedFile.value = null
    return
  }
  if (file.size > MAX_BYTES) {
    error.value = 'Размер файла превышает 50 МБ.'
    selectedFile.value = null
    return
  }
  selectedFile.value = file
  loading.value = true
  try {
    const preview = await api.inspectBook(file)
    title.value = preview.title || file.name.replace(/\.[^.]+$/, '')
    author.value = preview.author || ''
    genre.value = preview.genre || 'Без жанра'
    isbn.value = preview.isbn || ''
    year.value = preview.year ? String(preview.year) : ''
    matches.value = preview.matches ?? []
    if (matches.value.length > 0) {
      warningText.value = 'В каталоге уже есть похожая книга. Продолжить все равно?'
    }
  } catch (err) {
    selectedFile.value = null
    error.value = err instanceof Error ? err.message : 'Ошибка разбора файла'
  } finally {
    loading.value = false
  }
}

async function submitUpload(force: boolean) {
  if (!selectedFile.value) return
  error.value = ''
  loading.value = true
  try {
    const form = new FormData()
    form.append('file', selectedFile.value)
    form.append('title', title.value)
    form.append('author', author.value)
    form.append('genre', genre.value || 'Без жанра')
    form.append('isbn', isbn.value.trim())
    const yearStr = String(year.value ?? '').trim(); form.append('year', yearStr)
    if (description.value.trim()) form.append('description', description.value.trim())
    form.append('force', force ? 'true' : 'false')
    form.append('add_to_shelf', 'true')

    const result = await api.uploadBook(form)
    if (result.status === 'duplicate_found') {
      matches.value = result.matches ?? []
      warningText.value = result.message || 'В каталоге уже есть похожая книга. Продолжить все равно?'
      return
    }
    emit('uploaded')
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Ошибка загрузки'
  } finally {
    loading.value = false
  }
}

async function addExisting(book: BookResponse) {
  try {
    await api.addToShelf(book.id)
    emit('picked-existing', book)
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Не удалось добавить книгу на полку'
  }
}
</script>

<template>
  <div class="modal-backdrop" @click.self="emit('close')">
    <div class="modal modal-wide">
      <h2>Загрузка книги</h2>
      <form class="stack" @submit.prevent="submitUpload(!!warningText)">
        <label>
          Файл книги (EPUB, FB2, PDF, до 50 МБ)
          <input type="file" :disabled="loading" accept=".epub,.fb2,.pdf" @change="onFileChange" />
        </label>

        <div class="grid-two">
          <label>
            Название
            <input v-model="title" type="text" required />
          </label>
          <label>
            Автор
            <input v-model="author" type="text" required />
          </label>
          <label>
            Жанр
            <input v-model="genre" type="text" />
          </label>
          <label>
            Год издания
            <input v-model="year" type="number" min="1000" max="2100" />
          </label>
          <label>
            ISBN
            <input v-model="isbn" type="text" placeholder="978-5-..." />
          </label>
        </div>

        <label>
          Описание
          <textarea v-model="description" rows="2" placeholder="Краткая аннотация"></textarea>
        </label>

        <div v-if="warningText" class="warning-box">
          <p class="warning-title">{{ warningText }}</p>
          <ul class="match-list">
            <li v-for="m in matches" :key="m.id">
              <span><strong>{{ m.title }}</strong> — {{ m.author }} <template v-if="m.year">({{ m.year }})</template></span>
              <button type="button" class="btn btn-sm" @click="addExisting(m)">Добавить на полку</button>
            </li>
          </ul>
          <div class="warning-actions">
            <button type="button" class="btn" @click="emit('close')">Отменить загрузку</button>
            <button type="submit" class="btn btn-primary" :disabled="loading">
              Продолжить все равно
            </button>
          </div>
        </div>

        <p v-if="error" class="error-text">{{ error }}</p>

        <div v-if="!warningText" class="modal-actions">
          <button type="button" class="btn" @click="emit('close')">Отмена</button>
          <button type="submit" class="btn btn-primary" :disabled="!selectedFile || loading">
            Загрузить книгу
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
