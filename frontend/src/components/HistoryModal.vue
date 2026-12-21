<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '../api/client'
import type { BookResponse, HistoryEntry } from '../api/schema'

const props = defineProps<{ book: BookResponse }>()
const emit = defineEmits<{ (e: 'close'): void }>()
const history = ref<HistoryEntry[]>([])
const message = ref('Загрузка…')
const names: Record<string, string> = {
  title: 'Название', author: 'Автор', genre: 'Жанр', isbn: 'ISBN', year: 'Год', description: 'Описание'
}

onMounted(async () => {
  try {
    history.value = await api.history(props.book.id)
    message.value = history.value.length ? '' : 'Записей пока нет.'
  } catch (error) {
    message.value = error instanceof Error ? error.message : 'Ошибка загрузки истории'
  }
})
</script>

<template>
  <div class="modal-backdrop" @click.self="emit('close')">
    <section class="modal modal-wide" role="dialog" aria-modal="true" aria-labelledby="history-title">
      <h2 id="history-title">История правок</h2>
      <p>«{{ book.title }}»</p>
      <p v-if="message">{{ message }}</p>
      <article v-for="entry in history" :key="entry.id" class="history-entry">
        <small>{{ new Date(entry.changed_at).toLocaleString('ru-RU') }} · Пользователь № {{ entry.editor_id }}</small>
        <p v-for="(change, key) in entry.changes" :key="key">
          <strong>{{ names[key] ?? key }}</strong> · {{ change.old ?? '—' }} → {{ change.new ?? '—' }}
        </p>
      </article>
      <div class="modal-actions"><button class="btn" @click="emit('close')">Закрыть</button></div>
    </section>
  </div>
</template>
