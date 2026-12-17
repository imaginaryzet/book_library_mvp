<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../api/client'
import type { BookResponse } from '../api/schema'

const props = defineProps<{ book: BookResponse }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'saved', book: BookResponse): void
}>()

const title = ref(props.book.title)
const author = ref(props.book.author)
const genre = ref(props.book.genre)
const isbn = ref(props.book.isbn || '')
const year = ref(props.book.year ? String(props.book.year) : '')
const description = ref(props.book.description || '')
const error = ref('')
const loading = ref(false)

async function save() {
  error.value = ''
  loading.value = true
  try {
    const updated = await api.updateBook(props.book.id, {
      title: title.value,
      author: author.value,
      genre: genre.value,
      isbn: isbn.value.trim() || null,
      year: String(year.value ?? '').trim() ? Number(year.value) : null,
      description: description.value.trim() || null
    })
    emit('saved', updated)
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Не удалось сохранить изменения'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="modal-backdrop" @click.self="emit('close')">
    <div class="modal modal-wide">
      <h2>Редактирование карточки</h2>
      <form class="stack" @submit.prevent="save">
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
            <input v-model="isbn" type="text" />
          </label>
        </div>
        <label>
          Описание
          <textarea v-model="description" rows="3"></textarea>
        </label>
        <p v-if="error" class="error-text">{{ error }}</p>
        <div class="modal-actions">
          <button type="button" class="btn" @click="emit('close')">Отмена</button>
          <button type="submit" class="btn btn-primary" :disabled="loading">Сохранить</button>
        </div>
      </form>
    </div>
  </div>
</template>
