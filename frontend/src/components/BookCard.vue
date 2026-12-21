<script setup lang="ts">
import type { BookResponse, Role } from '../api/schema'

defineProps<{
  book: BookResponse
  mode: 'catalog' | 'shelf'
  role: Role
}>()

const emit = defineEmits<{
  (e: 'download', book: BookResponse): void
  (e: 'add-shelf', book: BookResponse): void
  (e: 'remove-shelf', book: BookResponse): void
  (e: 'edit', book: BookResponse): void
  (e: 'delete-catalog', book: BookResponse): void
  (e: 'history', book: BookResponse): void
}>()
</script>

<template>
  <article class="book-card" :class="{ 'is-deleted': book.status === 'deleted' }">
    <div class="card-head">
      <span class="genre-badge">{{ book.genre }}</span>
      <span v-if="book.year" class="year-label">{{ book.year }}</span>
      <span v-if="book.status === 'deleted'" class="deleted-badge">Удалена</span>
    </div>

    <h3 class="book-title">{{ book.title }}</h3>
    <p class="book-author">{{ book.author }}</p>

    <p v-if="book.description" class="book-desc">{{ book.description }}</p>
    <p v-if="book.isbn" class="book-isbn">ISBN: {{ book.isbn }}</p>

    <p v-if="book.status === 'deleted'" class="error-text">Книга удалена из каталога</p>
    <div class="card-actions">
      <button
        type="button"
        class="btn btn-primary"
        :data-test="'download-btn'"
        :disabled="book.status === 'deleted'"
        @click="emit('download', book)"
      >
        Скачать
      </button>

      <template v-if="role !== 'guest'">
        <button
          v-if="mode === 'catalog' && !book.in_shelf && book.status === 'active'"
          type="button"
          class="btn"
          @click="emit('add-shelf', book)"
        >
          На полку
        </button>
        <button
          v-else-if="book.in_shelf || mode === 'shelf'"
          type="button"
          class="btn"
          @click="emit('remove-shelf', book)"
        >
          Убрать с полки
        </button>

        <button
          v-if="book.status === 'active'"
          type="button"
          class="btn"
          @click="emit('edit', book)"
        >
          Править
        </button>

        <button
          v-if="role === 'admin' && book.status === 'active'"
          type="button"
          class="btn btn-danger"
          @click="emit('delete-catalog', book)"
        >
          Удалить
        </button>
        <button v-if="role === 'admin'" type="button" class="btn" @click="emit('history', book)">История</button>
      </template>
    </div>
  </article>
</template>
